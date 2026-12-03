"""Contact sheets with real sample photographs placed in the catalog frames.

A slot stays empty when no sample matches its shot type and required people.
Frames are preview-sized. Nothing here is a 300 dpi print master.
"""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw

from app.template_library.catalog_photos import assign_album
from app.template_library.premium_catalog import build_catalog_spread, gate_catalog, paper_color
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER

OUT = ROOT / "fixtures" / "spread_library" / "catalog-contacts"
REPORT = ROOT / "fixtures" / "spread_library" / "reports" / "catalog-gate.json"
INK = (40, 36, 32)


@lru_cache(maxsize=256)
def _source(path: str) -> Image.Image:
    image = Image.open(path).convert("RGB")
    image.thumbnail((360, 360))
    return image


def _shape(slot, look: str) -> str:
    ratio = slot.w / max(1, slot.h)
    if slot.shot_type in {"details_props", "kolam_vilakku"} and 0.75 < ratio < 1.35:
        return "circle"
    if look != "candid" and ratio < 0.82:
        return "arch"
    if look == "candid" and ratio > 2.4:
        return "capsule"
    return "rect"


def _cover(photo: dict, width: int, height: int, paper: tuple[int, int, int]) -> Image.Image:
    image = Image.open(photo["path"]).convert("RGB")
    x, y, cw, ch = photo["crop"]
    cropped = image.crop((x, y, x + cw, y + ch))
    pad = float(photo.get("top_pad") or 0)
    if pad <= 0.001:
        return cropped.resize((max(1, width), max(1, height)), Image.Resampling.BILINEAR)
    canvas = Image.new("RGB", (max(1, width), max(1, height)), paper)
    fitted = cropped.resize((max(1, width), max(1, int(height * (1 - pad)))), Image.Resampling.BILINEAR)
    canvas.paste(fitted, (0, height - fitted.height))
    return canvas


def _thumb(spread, photos, box: int) -> Image.Image:
    paper = paper_color(spread.event, spread.look)
    image = Image.new("RGB", (box, box), (24, 24, 24))
    draw = ImageDraw.Draw(image)
    scale = (box - 8) / max(spread.width, spread.height)
    ox = 4 + (box - 8 - spread.width * scale) / 2
    oy = 16 + (box - 20 - spread.height * scale) / 2
    pw, ph = spread.width * scale, spread.height * scale
    draw.rectangle((ox, oy, ox + pw, oy + ph), fill=paper)
    for slot, photo in zip(spread.slots, photos):
        x0 = ox + slot.x * scale
        y0 = oy + slot.y * scale
        x1 = ox + (slot.x + slot.w) * scale
        y1 = oy + (slot.y + slot.h) * scale
        w = max(1, int(x1 - x0))
        h = max(1, int(y1 - y0))
        shape = _shape(slot, spread.look)
        if photo is not None:
            image.paste(_cover(photo, w, h, paper), (int(x0), int(y0)))
        else:
            draw.rectangle((x0, y0, x1, y1), fill=(paper[0] - 12, paper[1] - 12, paper[2] - 8))
        draw.rectangle((x0, y0, x1, y1), outline=INK)
        if slot.border:
            pad = max(1, int(slot.border * scale * 0.15))
            draw.rectangle((x0 + pad, y0 + pad, x1 - pad, y1 - pad), outline=INK)
    fold = ox + pw / 2 if spread.width >= spread.height else None
    if fold is not None:
        draw.line((fold, oy, fold, oy + ph), fill=(160, 120, 70), width=1)
    draw.text((4, 2), f"{spread.index} {spread.chapter}", fill=(230, 230, 230))
    return image


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    counts = gate_catalog()
    REPORT.write_text(json.dumps(counts, indent=2), encoding="utf-8")
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    spreads = [build_catalog_spread(event, look, orientation, size, index) for index in range(1, 51)]
                    placed = assign_album(spreads)
                    thumbs = [_thumb(spread, photos, 150) for spread, photos in zip(spreads, placed)]
                    cols = 10
                    gap = 6
                    rows = 5
                    sheet = Image.new("RGB", (cols * 150 + (cols + 1) * gap, rows * 150 + (rows + 1) * gap + 18), (12, 12, 12))
                    draw = ImageDraw.Draw(sheet)
                    draw.text((gap, 2), f"{event}  {look}  {orientation}  {size}  photos placed where they match  print-ready 0", fill=(220, 220, 220))
                    for number, thumb in enumerate(thumbs):
                        x = gap + (number % cols) * (150 + gap)
                        y = 18 + gap + (number // cols) * (150 + gap)
                        sheet.paste(thumb, (x, y))
                    sheet.save(OUT / f"{event}-{look}-{orientation}-{size}.jpg", quality=82)
                    print(event, look, orientation, size, flush=True)
    print(json.dumps(counts), flush=True)


if __name__ == "__main__":
    main()
