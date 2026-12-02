#!/usr/bin/env python3
"""
Seed the programmatic template library into ATU DB + storage.

Preserves SAMPLE template ids (a1111111-…) — library uses uuid5 under b2222222-….

Usage:
  python -m scripts.generate_template_library   # if fixtures missing
  python -m scripts.seed_template_library
  python -m scripts.seed_template_library --force
  python -m scripts.seed_template_library --event wedding
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings
from app.database import AsyncSessionLocal, Base, engine
from app.models import Template, TemplateSlot
from app.storage import (
    build_template_folder,
    ensure_dir,
    public_storage_url,
    relative_to_storage,
)

FIXTURES = ROOT / "fixtures" / "template_library"


def _preview_png(path: Path, title: str, canvas: dict, sheet_count: int) -> None:
    w, h = int(canvas.get("width", 1200)), int(canvas.get("height", 400))
    pw, ph = 1200, max(220, int(1200 * h / max(w, 1)))
    img = Image.new("RGB", (pw, ph), (22, 28, 36))
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 16, pw - 16, ph - 16], outline=(196, 168, 96), width=3)
    # Fake multi-sheet strip
    for i in range(min(sheet_count, 8)):
        x0 = 40 + i * ((pw - 80) // max(min(sheet_count, 8), 1))
        draw.rectangle([x0, ph // 2 - 40, x0 + 60, ph // 2 + 40], outline=(120, 140, 160), width=1)
    draw.text((40, 28), title[:70], fill=(245, 235, 210))
    draw.text((40, ph - 40), f"{sheet_count} sheets", fill=(180, 190, 200))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")


async def seed(*, force: bool = False, event: str | None = None, generate: bool = True) -> dict:
    catalog_path = FIXTURES / "catalog.json"
    sample_event_catalog = FIXTURES / "wedding" / "event_catalog.json"
    needs_generate = (not catalog_path.exists()) or (generate and not sample_event_catalog.exists())
    if needs_generate:
        # Materialize full library fixtures (50× events) when missing.
        from app.template_library.events import TEMPLATES_PER_EVENT
        from app.template_library.generator import generate_all_library

        print(f"Generating template library → {FIXTURES} …")
        generate_all_library(FIXTURES, count_per_event=TEMPLATES_PER_EVENT)
    if not catalog_path.exists():
        raise SystemExit(
            f"Missing {catalog_path}. Run: python -m scripts.generate_template_library"
        )
    catalog = json.loads(catalog_path.read_text())
    event_keys = [event] if event else list(catalog.get("events") or {})

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    seeded = 0
    skipped = 0
    async with AsyncSessionLocal() as session:
        for event_key in event_keys:
            event_dir = FIXTURES / event_key
            event_catalog_path = event_dir / "event_catalog.json"
            if not event_catalog_path.exists():
                print(f"skip {event_key}: no event_catalog.json")
                continue
            event_catalog = json.loads(event_catalog_path.read_text())
            for entry in event_catalog.get("templates") or []:
                template_id = entry["id"]
                folder = FIXTURES / entry["path"]
                blueprint_path = folder / "blueprint.json"
                if not blueprint_path.exists():
                    print(f"skip missing blueprint {entry.get('key')}")
                    continue
                blueprint = json.loads(blueprint_path.read_text())

                existing = await session.get(Template, template_id)
                if existing and not force:
                    skipped += 1
                    continue
                if existing and force:
                    await session.delete(existing)
                    await session.flush()

                event_type = blueprint["event_type"]
                orientation = blueprint["orientation"]
                sheet_size = blueprint["sheet_size"]
                style_type = blueprint["style_type"]
                canvas = blueprint["canvas"]

                dest = build_template_folder(
                    event_type, orientation, sheet_size, style_type, template_id
                )
                ensure_dir(dest / "masks")
                bp_out = dest / "blueprint.json"
                preview_out = dest / "preview.png"
                layers_src = folder / "psd_layer_names.txt"
                if layers_src.exists():
                    (dest / "psd_layer_names.txt").write_text(layers_src.read_text())
                (dest / "template.psd.placeholder").write_text(
                    "Library fixture — author PSD from psd_layer_names.txt\n"
                )
                bp_out.write_text(json.dumps(blueprint, indent=2))
                _preview_png(
                    preview_out,
                    style_type,
                    canvas,
                    int(blueprint.get("sheet_count") or len(blueprint.get("sheets") or []) or 1),
                )

                session.add(
                    Template(
                        id=template_id,
                        event_type=event_type,
                        orientation=orientation,
                        sheet_size=sheet_size,
                        style_type=style_type,
                        style_family=blueprint.get("style_family"),
                        resolution_dpi=blueprint.get("resolution_dpi"),
                        color_mode=blueprint.get("color_mode"),
                        bit_depth=blueprint.get("bit_depth"),
                        folder_path=relative_to_storage(dest),
                        preview_url=public_storage_url(relative_to_storage(preview_out)),
                        blueprint_path=public_storage_url(relative_to_storage(bp_out)),
                        canvas_width=int(canvas["width"]),
                        canvas_height=int(canvas["height"]),
                    )
                )
                for slot in blueprint.get("slots") or []:
                    bbox = slot["bbox"]
                    brief = slot.get("slot_brief") or {}
                    session.add(
                        TemplateSlot(
                            template_id=template_id,
                            slot_name=slot["slot_name"],
                            x=int(bbox["x"]),
                            y=int(bbox["y"]),
                            width=int(bbox["w"]),
                            height=int(bbox["h"]),
                            mask_type=slot.get("mask_type") or "alpha",
                            mask_path=None,
                            vector_data={
                                "vector_path": slot.get("vector_path"),
                                "bbox_norm": slot.get("bbox_norm"),
                                "overlaps_with": slot.get("overlaps_with") or [],
                                "instruction_text": slot.get("instruction_text"),
                                "slot_brief": brief,
                            },
                            transform_matrix=slot.get("transform_matrix") or [1, 0, 0, 1, 0, 0],
                            z_index=int(slot.get("z_index") or 0),
                            blend_mode=slot.get("blend_mode") or "normal",
                        )
                    )
                await session.commit()
                seeded += 1
            print(f"{event_key}: seeded batch ok")

    return {"seeded": seeded, "skipped": skipped, "public_base_url": settings.public_base_url}


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed ATU template library")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--event", type=str, default=None)
    parser.add_argument(
        "--no-generate",
        action="store_true",
        help="Do not regenerate fixtures (require existing catalog + blueprints)",
    )
    args = parser.parse_args()
    result = asyncio.run(
        seed(force=args.force, event=args.event, generate=not args.no_generate)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
