#!/usr/bin/env python3
"""
Seed the Drive 15×28 real PSD Gambit pack (Candid style family).

Loads fixtures/real_psd_pack/*/blueprint.json — geometry from Rectangle shape
frames with needs_briefing slots (no invented role briefs).

Optionally re-parse from a local extracted zip folder:
  python -m scripts.seed_real_psd_pack --from-psd-dir /path/to/15X28

Usage:
  python -m scripts.seed_real_psd_pack
  python -m scripts.seed_real_psd_pack --force
"""
from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import delete as sa_delete

from app.blueprint import extract_psd_blueprint
from app.config import settings
from app.database import AsyncSessionLocal, Base, engine
from app.models import Template, TemplateSlot
from app.storage import (
    build_template_folder,
    ensure_dir,
    public_storage_url,
    relative_to_storage,
)

FIXTURES = ROOT / "fixtures" / "real_psd_pack"


async def _seed_from_fixtures(*, force: bool) -> list[str]:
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

            layers_src = folder / "psd_layer_names.txt"
            if layers_src.exists():
                (dest / "psd_layer_names.txt").write_text(layers_src.read_text())
            placeholder = folder / "template.psd.placeholder"
            if placeholder.exists():
                (dest / "template.psd.placeholder").write_text(placeholder.read_text())

            bp_out.write_text(json.dumps(blueprint, indent=2))
            preview_src = folder / "preview.png"
            if preview_src.exists():
                shutil.copy2(preview_src, preview_out)
            else:
                from PIL import Image, ImageDraw

                img = Image.new("RGB", (1200, 643), (40, 36, 48))
                ImageDraw.Draw(img).text((40, 300), sample.get("title") or key, fill=(240, 220, 200))
                img.save(preview_out)

            # Rectangular masks from bbox (same as PSD extract path).
            from PIL import Image

            cw, ch = int(canvas["width"]), int(canvas["height"])
            for slot in blueprint.get("slots") or []:
                bbox = slot["bbox"]
                mask_name = f"{slot['slot_name']}.png".replace("/", "_")
                # sanitize like blueprint._safe_mask_filename
                import re

                mask_name = re.sub(r"[^A-Za-z0-9._-]+", "_", slot["slot_name"]).strip("._") or "slot"
                mask_name = f"{mask_name}.png"
                mask = Image.new("L", (cw, ch), color=0)
                region = Image.new("L", (max(int(bbox["w"]), 1), max(int(bbox["h"]), 1)), color=255)
                mask.paste(region, (int(bbox["x"]), int(bbox["y"])))
                mask.save(masks_dir / mask_name)
                slot["mask_path"] = f"masks/{mask_name}"
            bp_out.write_text(json.dumps(blueprint, indent=2))

            template = Template(
                id=template_id,
                event_type=event_type,
                orientation=orientation,
                sheet_size=sheet_size,
                style_type=style_type,
                style_family=blueprint.get("style_family") or "candid",
                resolution_dpi=blueprint.get("resolution_dpi") or 300,
                color_mode=blueprint.get("color_mode") or "RGB",
                bit_depth=blueprint.get("bit_depth") or 16,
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
                mask_rel = slot.get("mask_path")
                session.add(
                    TemplateSlot(
                        template_id=template_id,
                        slot_name=slot["slot_name"],
                        x=int(bbox["x"]),
                        y=int(bbox["y"]),
                        width=int(bbox["w"]),
                        height=int(bbox["h"]),
                        mask_type=slot.get("mask_type") or "vector",
                        mask_path=public_storage_url(relative_to_storage(dest / mask_rel))
                        if mask_rel
                        else None,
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
            print(
                f"seeded {key}: {template_id} "
                f"({len(blueprint.get('slots') or [])} slots, style_family=candid)"
            )
            seeded.append(template_id)
    return seeded


async def _seed_from_psd_dir(psd_dir: Path, *, force: bool) -> list[str]:
    """Parse real PSDs from an extracted 15X28 folder (optional)."""
    catalog = json.loads((FIXTURES / "catalog.json").read_text())
    by_source = {s["source_psd"]: s for s in catalog.get("samples") or []}
    seeded: list[str] = []

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        for psd_path in sorted(psd_dir.glob("*.psd")):
            sample = by_source.get(psd_path.name)
            if not sample:
                print(f"skip unmatched PSD {psd_path.name}")
                continue
            template_id = sample["id"]
            existing = await session.get(Template, template_id)
            if existing and force:
                await session.execute(
                    sa_delete(TemplateSlot).where(TemplateSlot.template_id == template_id)
                )
                await session.delete(existing)
                await session.flush()
            elif existing:
                print(f"exists {psd_path.name} — skip")
                seeded.append(template_id)
                continue

            event_type = "wedding"
            orientation = "landscape"
            sheet_size = "15x28"
            style_type = "candid-drive-15x28"
            dest = build_template_folder(
                event_type, orientation, sheet_size, style_type, template_id
            )
            masks_dir = dest / "masks"
            ensure_dir(masks_dir)
            dest_psd = dest / "template.psd"
            shutil.copy2(psd_path, dest_psd)
            blueprint = extract_psd_blueprint(
                template_id=template_id,
                event_type=event_type,
                orientation=orientation,
                sheet_size=sheet_size,
                style_type=style_type,
                psd_path=dest_psd,
                preview_path=dest / "preview.png",
                blueprint_path=dest / "blueprint.json",
                masks_dir=masks_dir,
                style_family="candid",
                resolution_dpi=300,
                color_mode="RGB",
                bit_depth=16,
            )
            template = Template(
                id=template_id,
                event_type=event_type,
                orientation=orientation,
                sheet_size=sheet_size,
                style_type=style_type,
                style_family=blueprint.style_family or "candid",
                resolution_dpi=blueprint.resolution_dpi or 300,
                color_mode=blueprint.color_mode or "RGB",
                bit_depth=blueprint.bit_depth or 16,
                folder_path=relative_to_storage(dest),
                preview_url=public_storage_url(relative_to_storage(dest / "preview.png")),
                blueprint_path=public_storage_url(relative_to_storage(dest / "blueprint.json")),
                canvas_width=blueprint.canvas.width,
                canvas_height=blueprint.canvas.height,
            )
            session.add(template)
            for slot in blueprint.slots:
                session.add(
                    TemplateSlot(
                        template_id=template_id,
                        slot_name=slot.slot_name,
                        x=slot.bbox.x,
                        y=slot.bbox.y,
                        width=slot.bbox.w,
                        height=slot.bbox.h,
                        mask_type=slot.mask_type,
                        mask_path=public_storage_url(
                            relative_to_storage(dest / (slot.mask_path or ""))
                        )
                        if slot.mask_path
                        else None,
                        vector_data={
                            "vector_path": slot.vector_path,
                            "bbox_norm": slot.bbox_norm.model_dump() if slot.bbox_norm else None,
                            "overlaps_with": slot.overlaps_with,
                            "instruction_text": slot.instruction_text,
                            "slot_brief": slot.slot_brief.model_dump(exclude_none=True)
                            if slot.slot_brief
                            else None,
                        },
                        transform_matrix=slot.transform_matrix,
                        z_index=slot.z_index,
                        blend_mode=slot.blend_mode,
                    )
                )
            await session.commit()
            print(f"parsed+seeded {psd_path.name}: {len(blueprint.slots)} slots")
            seeded.append(template_id)
    return seeded


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Drive 15×28 Candid Gambit pack")
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--from-psd-dir",
        type=Path,
        default=None,
        help="Optional path to extracted 15X28/*.psd for live parse ingest",
    )
    args = parser.parse_args()
    if args.from_psd_dir:
        ids = asyncio.run(_seed_from_psd_dir(args.from_psd_dir, force=args.force))
    else:
        ids = asyncio.run(_seed_from_fixtures(force=args.force))
    print(f"Done. {len(ids)} real-pack templates ready. ATU base: {settings.public_base_url}")


if __name__ == "__main__":
    main()
