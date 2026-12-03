"""Draw one contact sheet per catalog cell. Frames only; photographs are not scaled up."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw

from app.template_library.premium_catalog import build_catalog_spread
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER

OUT = ROOT / "fixtures" / "spread_library" / "catalog-contacts"
PAPER = (236, 228, 214)
INK = (40, 36, 32)
HERO = (90, 72, 58)


def _thumb(spread, box: int) -> Image.Image:
    image = Image.new("RGB", (box, box), (24, 24, 24))
    draw = ImageDraw.Draw(image)
    scale = (box - 8) / max(spread.width, spread.height)
    ox = 4 + (box - 8 - spread.width * scale) / 2
    oy = 16 + (box - 20 - spread.height * scale) / 2
    pw, ph = spread.width * scale, spread.height * scale
    draw.rectangle((ox, oy, ox + pw, oy + ph), fill=PAPER)
    for slot in spread.slots:
        draw.rectangle(
            (
                ox + slot.x * scale,
                oy + slot.y * scale,
                ox + (slot.x + slot.w) * scale,
                oy + (slot.y + slot.h) * scale,
            ),
            outline=HERO if slot.required_roles else INK,
            width=2 if slot.requirement == "required" else 1,
        )
    draw.text((4, 2), f"{spread.index} {spread.archetype}", fill=(230, 230, 230))
    return image


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # The CatalogSlot has no order_mark; the highlighter uses shot type only.
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    thumbs = []
                    for index in range(1, 51):
                        spread = build_catalog_spread(event, look, orientation, size, index)
                        thumbs.append(_thumb(spread, 150))
                    cols = 10
                    gap = 6
                    rows = 5
                    sheet = Image.new("RGB", (cols * 150 + (cols + 1) * gap, rows * 150 + (rows + 1) * gap + 18), (12, 12, 12))
                    draw = ImageDraw.Draw(sheet)
                    draw.text((gap, 2), f"{event}  {look}  {orientation}  {size}  50 spreads  print-ready 0", fill=(220, 220, 220))
                    for number, thumb in enumerate(thumbs):
                        x = gap + (number % cols) * (150 + gap)
                        y = 18 + gap + (number // cols) * (150 + gap)
                        sheet.paste(thumb, (x, y))
                    sheet.save(OUT / f"{event}-{look}-{orientation}-{size}.jpg", quality=80)
                    print(event, look, orientation, size, flush=True)


if __name__ == "__main__":
    main()
