#!/usr/bin/env python3
"""
Seed SAMPLE ATU templates for demo albums (Wedding, Reception, Engagement,
Baby Shower, Valaikappu, Birthday, Corporate).

Loads fixtures/sample_templates/*/blueprint.json into the ATU DB + storage
with instruction_text + slot_brief (atu-slot-brief-v1). No Photoshop required.

Usage (from ATU-Backend root):
  python -m scripts.seed_sample_templates
  python -m scripts.seed_sample_templates --force   # replace existing sample ids
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal, Base, engine
from app.models import Template, TemplateSlot
from app.storage import (
    build_template_folder,
    ensure_dir,
    public_storage_url,
    relative_to_storage,
)

FIXTURES = ROOT / "fixtures" / "sample_templates"


def _preview_png(path: Path, title: str, canvas: dict) -> None:
    w, h = int(canvas.get("width", 1200)), int(canvas.get("height", 400))
    # Smaller preview for storage
    pw, ph = 1200, max(200, int(1200 * h / max(w, 1)))
    img = Image.new("RGB", (pw, ph), (28, 32, 40))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, pw - 20, ph - 20], outline=(180, 160, 90), width=3)
    draw.text((40, ph // 2 - 10), title[:60], fill=(240, 230, 200))
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="PNG")


async def seed(*, force: bool = False) -> list[str]:
    catalog_path = FIXTURES / "catalog.json"
    if not catalog_path.exists():
        raise SystemExit(f"Missing catalog: {catalog_path}")

    catalog = json.loads(catalog_path.read_text())
    seeded: list[str] = []

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        for sample in catalog.get("samples") or []:
            key = sample["key"]
            template_id = sample["id"]
            folder = FIXTURES / key
            blueprint_path = folder / "blueprint.json"
            if not blueprint_path.exists():
                print(f"skip {key}: no blueprint.json")
                continue
            blueprint = json.loads(blueprint_path.read_text())

            existing = await session.get(Template, template_id)
            if existing and not force:
                print(f"exists {key} ({template_id}) — skip (use --force)")
                seeded.append(template_id)
                continue
            if existing and force:
                # Explicit slot delete — SQLite may not honor ORM cascade without FK PRAGMA
                from sqlalchemy import delete as sa_delete

                await session.execute(
                    sa_delete(TemplateSlot).where(TemplateSlot.template_id == template_id)
                )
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
            masks_dir = dest / "masks"
            ensure_dir(masks_dir)
            bp_out = dest / "blueprint.json"
            preview_out = dest / "preview.png"
            # Marker file documenting PSD layer naming (real PSDs optional)
            layers_src = folder / "psd_layer_names.txt"
            if layers_src.exists():
                (dest / "psd_layer_names.txt").write_text(layers_src.read_text())
            # Empty placeholder so upload folder shape matches PSD flow
            (dest / "template.psd.placeholder").write_text(
                "Sample fixture — replace with real PSD authored with layer names in psd_layer_names.txt\n"
            )
            bp_out.write_text(json.dumps(blueprint, indent=2))
            _preview_png(preview_out, sample.get("title") or style_type, canvas)

            template = Template(
                id=template_id,
                event_type=event_type,
                orientation=orientation,
                sheet_size=sheet_size,
                style_type=style_type,
                folder_path=relative_to_storage(dest),
                preview_url=public_storage_url(relative_to_storage(preview_out)),
                blueprint_path=public_storage_url(relative_to_storage(bp_out)),
                canvas_width=int(canvas["width"]),
                canvas_height=int(canvas["height"]),
            )
            session.add(template)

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
            print(f"seeded {key}: {template_id} ({len(blueprint.get('slots') or [])} slots)")
            seeded.append(template_id)

    return seeded


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed ATU sample templates")
    parser.add_argument("--force", action="store_true", help="Replace existing sample template ids")
    args = parser.parse_args()
    ids = asyncio.run(seed(force=args.force))
    print(f"Done. {len(ids)} sample templates ready. ATU base: {settings.public_base_url}")


if __name__ == "__main__":
    main()
