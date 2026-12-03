"""Contact sheets and full-size spreads from the album engine.

Each spread is rendered one at a time and closed, so memory stays low.
Spreads with no safe photograph for a frame show a dashed "manual review" frame.

    python -m scripts.render_library_results --cell wedding:traditional --out ../results/library
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw

from app.template_library.album_engine import fill_cell
from app.template_library.spread_render import render_page

COLS = 5
THUMB_W = 720


def contact_sheet(cell, path: Path) -> None:
    pages = cell.pages
    first = render_page(pages[0], long_side=THUMB_W, label=True)
    tw, th = first.size
    rows = (len(pages) + COLS - 1) // COLS
    pad = 24
    head = 90
    sheet = Image.new("RGB", (COLS * (tw + pad) + pad, head + rows * (th + pad) + pad), (236, 233, 228))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 24), f"{cell.event} · {cell.look} · {cell.orientation} · {cell.size} — {cell.filled}/50 filled, "
              f"{sum(1 for p in pages if p.review)} manual review", fill=(40, 36, 32))
    for n, page in enumerate(pages):
        image = first if n == 0 else render_page(page, long_side=THUMB_W, label=True)
        x = pad + (n % COLS) * (tw + pad)
        y = head + (n // COLS) * (th + pad)
        sheet.paste(image.resize((tw, th)), (x, y))
        image.close()
    sheet.save(path, quality=88)
    sheet.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cell", action="append", required=True, help="event:look")
    parser.add_argument("--orientation", default="landscape")
    parser.add_argument("--size", default="15x28")
    parser.add_argument("--spreads", default="1,2,3,4,5,6")
    parser.add_argument("--long-side", type=int, default=2000)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for spec in args.cell:
        event, look = spec.split(":")
        cell = fill_cell(event, look, args.orientation, args.size)
        stem = f"{event}-{look}-{args.orientation}-{args.size}"
        contact_sheet(cell, out / f"{stem}-contact.jpg")
        for index in [int(i) for i in args.spreads.split(",")]:
            image = render_page(cell.pages[index - 1], long_side=args.long_side, label=False)
            image.save(out / f"{stem}-spread-{index:02d}.png")
            image.close()
        summary[stem] = {
            "filled": cell.filled,
            "manual_review": [p.spread.index for p in cell.pages if p.review],
        }
        print(stem, cell.filled, flush=True)
    (out / "render-summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
