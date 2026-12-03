"""Premium spread archetypes.

Traditional, candid, and traditional + candid do not share a skeleton.
A one-photo spread is a fold-spanning or near-bleed block with an even margin.
Larger counts fill both pages from the same margin and the same gutter.
Safe inset is 10 mm and the near-bleed inset is 3 mm, at 300 dpi.
"""
from __future__ import annotations

from functools import lru_cache

from app.template_library.print_spec import CONFIRMED_EVENTS

_GRID = 16
# 10 mm and 3 mm at 300 dpi, snapped to the layout grid.
SAFE = 112
BLEED = 32
GUTTER = 64


def _snap(value: float) -> int:
    return int(value) // _GRID * _GRID


def _frame(box, aspect: float, align_x: str = "center", align_y: str = "center"):
    x, y, bw, bh = (_snap(v) for v in box)
    if bw < 480 or bh < 480 or aspect <= 0:
        return None
    if bw / bh >= aspect:
        height = bh
        width = _snap(height * aspect)
        if width > bw or width < 480:
            width = bw
            height = _snap(width / aspect)
    else:
        width = bw
        height = _snap(width / aspect)
        if height > bh or height < 480:
            height = bh
            width = _snap(height * aspect)
    if width < 480 or height < 480 or width > bw or height > bh:
        return None
    if abs(width / height - aspect) > 0.08:
        return None
    if align_x == "left":
        fx = x
    elif align_x == "right":
        fx = x + bw - width
    else:
        fx = x + (bw - width) / 2
    if align_y == "top":
        fy = y
    elif align_y == "bottom":
        fy = y + bh - height
    else:
        fy = y + (bh - height) / 2
    return (_snap(fx), _snap(fy), width, height)


def _pages(width: int, height: int, margin: int):
    margin = _snap(margin)
    gap = _snap(GUTTER / 2)
    if width >= height:
        mid = _snap(width / 2)
        left = (margin, margin, mid - margin - gap, height - 2 * margin)
        right = (mid + gap, margin, width - (mid + gap) - margin, height - 2 * margin)
        return left, right
    mid = _snap(height / 2)
    top = (margin, margin, width - 2 * margin, mid - margin - gap)
    bottom = (margin, mid + gap, width - 2 * margin, height - (mid + gap) - margin)
    return top, bottom


def _crosses(rect, width: int, height: int) -> bool:
    x, y, w, h = rect
    if width >= height:
        mid = width / 2
        return x + 80 < mid < x + w - 80
    mid = height / 2
    return y + 80 < mid < y + h - 80


def _lead(width: int, height: int, margin: int, aspect: float, mode: str = "even"):
    """One photograph crossing the fold, with an even margin."""
    if height > width and aspect > 1:
        aspect = 1 / aspect
    aspect = min(max(aspect, 0.62), 1.9)
    margin = _snap(max(0, margin))
    if mode == "bleed_tb":
        # Candid: the photograph runs off the top and bottom; the sides stay even.
        span_h = height
        span_w = width - 2 * margin
        y = 0
    elif mode == "title":
        # A designed title band, then one photograph filling the rest.
        band = _snap(height * (0.12 if margin < SAFE else 0.16))
        span_h = height - band - margin
        span_w = width - 2 * margin
        y = band
    else:
        span_w = width - 2 * margin
        span_h = height - 2 * margin
        y = None
    if span_w < 640 or span_h < 640:
        return None
    if span_w / span_h > aspect:
        h = _snap(span_h)
        w = _snap(min(span_w, h * aspect))
        h = _snap(w / aspect)
    else:
        w = _snap(span_w)
        h = _snap(min(span_h, w / aspect))
        w = _snap(min(span_w, h * aspect))
    x = _snap((width - w) / 2)
    if mode == "bleed_tb":
        y = 0
    elif y is None:
        y = _snap((height - h) / 2)
    else:
        y = _snap(y + max(0, (span_h - h) / 2))
    rect = (x, y, w, h)
    if w < 640 or h < 640 or not _crosses(rect, width, height):
        return None
    if x < 0 or y < 0 or x + w > width or y + h > height:
        return None
    return rect


def _split(box, count: int):
    x, y, w, h = box
    gutter = GUTTER
    inner = h - gutter * (count - 1)
    step = _snap(inner / count)
    if step < 480:
        return None
    boxes = []
    cursor = y
    for index in range(count):
        height = step if index < count - 1 else _snap(y + h - cursor)
        if height < 480:
            return None
        boxes.append((x, _snap(cursor), w, height))
        cursor += height + gutter
    return boxes


def _box(box):
    x, y, w, h = (_snap(v) for v in box)
    if w < 480 or h < 480:
        return None
    return (x, y, w, h)


def geometry(width: int, height: int, kind: str, count: int, margin: int, aspect: float):
    """Return (rects, shapes) for one archetype, or None."""
    margin = _snap(margin)
    if count <= 1 or kind in {"full_bleed", "fold_span", "panorama", "title", "hero_quiet"}:
        mode = {
            "full_bleed": "even",
            "fold_span": "bleed_tb",
            "panorama": "bleed_tb",
            "title": "title",
            "hero_quiet": "title",
        }.get(kind, "even")
        used = BLEED if kind in {"full_bleed", "fold_span", "panorama"} else margin
        if kind == "hero_quiet":
            used = margin + 32
        lead_aspect = 1.50 if kind in {"full_bleed", "fold_span", "panorama"} else aspect
        lead = _lead(width, height, used, lead_aspect, mode)
        if lead is None:
            return None
        return (lead,), ("rect",)
    left, right = _pages(width, height, margin)
    portrait = 0.75
    wide = aspect
    if kind in {"pair", "hero_companion", "mixed_pair"}:
        frames = [_box(left), _box(right)]
        if kind == "mixed_pair":
            shapes = ("arch", "rect")
        elif kind == "pair" and aspect < 1:
            shapes = ("arch", "arch")
        else:
            shapes = ("rect", "rect")
    elif kind in {"feature", "mixed_feature", "compound"}:
        parts = _split(right, 2)
        if not parts:
            return None
        frames = [_box(left), _box(parts[0]), _box(parts[1])]
        shapes = ("arch", "rect", "rect") if kind != "compound" else ("rect", "rect", "arch")
    elif kind in {"strip", "documentary"}:
        rows = 3 if kind == "documentary" and count >= 5 else 2
        parts = _split(right, rows)
        left_parts = _split(left, 2) if kind == "documentary" and count >= 5 else None
        if not parts:
            return None
        frames = [_box(part) for part in left_parts] if left_parts else [_box(left)]
        frames.extend(_box(part) for part in parts)
        shapes = tuple(["rect"] * len(frames))
    elif kind == "capsule":
        parts = _split(right, 3 if count >= 4 else 2)
        if not parts:
            return None
        frames = [_box(left)]
        frames.extend(_box(part) for part in parts)
        shapes = tuple(["rect"] + ["capsule"] * (len(frames) - 1))
    else:
        return None
    if any(frame is None for frame in frames):
        return None
    rects = tuple(frame for frame in frames if frame is not None)
    return rects, shapes[: len(rects)]


# Look palettes. The same index does not pick the same skeleton.
_PALETTE = {
    "traditional": ("full_bleed", "pair", "feature", "title", "compound"),
    "candid": ("fold_span", "hero_companion", "strip", "documentary", "capsule"),
    "traditional_candid": ("title", "mixed_pair", "mixed_feature", "capsule"),
}


def _desired_count(kind: str, chapter_kind: str, party: bool) -> int:
    if kind in {"full_bleed", "fold_span", "title"}:
        return 1
    if kind in {"pair", "hero_companion", "mixed_pair"}:
        return 2
    if kind in {"feature", "mixed_feature", "compound"}:
        return 3
    if kind == "capsule":
        return 4 if party else 3
    if kind == "strip":
        return 4 if party else 3
    if kind == "documentary":
        return 5 if party else 3
    return 2 if chapter_kind != "building" else 1


def plan_archetype(look: str, index: int, chapter_kind: str, party: bool, capacity: int) -> tuple[str, int]:
    """Pick a skeleton the photograph pool can actually fill."""
    palette = _PALETTE.get(look, _PALETTE["traditional"])
    kind = palette[(index - 1) % len(palette)]
    # Quiet chapters stay at one or two. Party chapters may go denser.
    if chapter_kind in {"building", "decor", "ritual_item"}:
        quiet = {
            "traditional": ("full_bleed", "title"),
            "candid": ("fold_span", "panorama"),
            "traditional_candid": ("title", "hero_quiet"),
        }[look]
        kind = quiet[index % 2]
        return kind, 1 if capacity >= 1 else 1
    count = _desired_count(kind, chapter_kind, party)
    # Alternate a quieter spread after a dense one.
    if index % 2 == 0 and count > 2 and not party:
        count = 2
        kind = {"traditional": "pair", "candid": "hero_companion", "traditional_candid": "mixed_pair"}[look]
    count = max(1, min(count, capacity))
    if count == 1 and kind not in {"full_bleed", "fold_span", "title"}:
        kind = {"traditional": "full_bleed", "candid": "fold_span", "traditional_candid": "title"}[look]
    elif count == 2 and kind in {"feature", "strip", "documentary", "capsule", "compound", "mixed_feature"}:
        kind = {"traditional": "pair", "candid": "hero_companion", "traditional_candid": "mixed_pair"}[look]
    return kind, count


def _fallback(width: int, height: int, token: int):
    """A unique fold-crossing frame. The token space is larger than the catalog."""
    margin = 64 + (token % 28) * 16
    cut_w = ((token // 28) % 18) * 16
    cut_h = ((token // 504) % 14) * 16
    shift = ((token // 7056) % 10) * 16
    if width >= height:
        w = _snap(max(1200, width - 2 * margin - cut_w))
        h = _snap(max(800, min(height - 2 * margin - cut_h, w / 1.45)))
        w = _snap(min(w, h * 1.9))
    else:
        h = _snap(max(1200, height - 2 * margin - cut_h))
        w = _snap(max(800, min(width - 2 * margin - cut_w, h * 0.72)))
        h = _snap(min(h, w / 0.55))
    x = _snap((width - w) / 2 + (shift if token % 2 == 0 else -shift))
    y = _snap((height - h) / 2)
    x = max(0, min(x, width - w))
    y = max(0, min(y, height - h))
    rect = (_snap(x), _snap(y), _snap(w), _snap(h))
    if rect[2] < 640 or rect[3] < 640:
        return None
    if rect[0] + rect[2] > width or rect[1] + rect[3] > height:
        return None
    if not _crosses(rect, width, height):
        return None
    return "fold_span", (rect,), ("rect",)


def _fallback_pair(width: int, height: int, token: int):
    """Two page frames. Their sizes are independent, so the catalog can stay unique."""
    margin = 64 + (token % 12) * 16
    left, right = _pages(width, height, margin)
    aspects = (0.70, 0.78, 0.90, 1.20, 1.45, 1.70)
    left_aspect = aspects[(token // 12) % len(aspects)]
    right_aspect = aspects[(token // 72) % len(aspects)]
    shift = ((token // 432) % 6) * 16
    a = _frame(left, left_aspect, "left" if token % 2 == 0 else "center", "top" if token % 3 == 0 else "center")
    b = _frame(right, right_aspect, "right" if token % 2 == 0 else "center", "bottom" if token % 3 == 0 else "center")
    if a is None or b is None:
        return None
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    a = (min(ax + shift, width - aw), ay, aw, ah)
    if a[0] < 0 or a[0] + aw > width:
        return None
    return "pair", (a, b), ("rect", "rect")


def layout_sheet(width: int, height: int, look: str, token: int, kind: str, count: int, party: bool):
    margin = SAFE + (token % 11) * 16
    aspect = 1.55 if party or kind in {"fold_span", "strip", "hero_companion"} else 0.75
    if kind in {"full_bleed", "fold_span", "title"}:
        aspect = 1.55 + (token % 5) * 0.05
    made = geometry(width, height, kind, count, margin, aspect)
    if made is None:
        made = _fallback(width, height, token)
        if made:
            return made
        return None
    rects, shapes = made
    return kind, rects, shapes


def sheet_plan(event: str, look: str, index: int) -> tuple[str, int, bool]:
    """Archetype and slot count for this spread. One chapter, clamped to the pool."""
    from app.template_library.cast import _look_allows, _pool
    from app.template_library.stories import STORIES
    from app.template_library.subject_tags import covers

    story = STORIES[event]
    chapter = story[(index - 1) % len(story)]
    party_keys = {"friends", "dance", "games", "feast", "guests", "candids"}
    party = chapter.key in party_keys
    photos = [photo for photo in _pool() if event in photo["events"] and _look_allows(photo["id"], look)]
    if chapter.subjects:
        capacity = sum(1 for photo in photos if not photo["faces"] and covers(photo["id"], chapter.subjects))
    else:
        cats = {
            "person": {"bride", "groom", "solo", "mother", "honoree", "leader", "baby", "priest", "guest"},
            "couple": {"couple", "pair"},
            "group": {"family", "group"},
            "ritual": {"ritual", "couple", "priest"},
            "building": {"building"},
            "decor": {"detail", "building"},
            "ritual_item": {"ritual_item", "detail"},
        }.get(chapter.content_type, {"couple", "bride", "groom"})
        capacity = sum(1 for photo in photos if photo["spec"].category in cats)
    kind, count = plan_archetype(look, index, chapter.content_type, party, max(1, capacity))
    return kind, count, party


_NAMES: dict[tuple[int, int], tuple[str, ...]] = {}


@lru_cache(maxsize=8)
def styled_catalog(width: int, height: int) -> tuple[tuple[tuple, tuple[str, ...]], ...]:
    seen: set[tuple] = set()
    ordered = []
    names = []
    for look in ("traditional", "candid", "traditional_candid"):
        for event_i, event in enumerate(CONFIRMED_EVENTS):
            for index in range(1, 51):
                kind, count, party = sheet_plan(event, look, index)
                made = None
                base = event_i * 50 + index
                for attempt in range(24):
                    token = base + attempt * 97
                    trial_kind, trial_count = kind, count
                    if attempt:
                        trial_count = max(1, count - (attempt % 3))
                        trial_kind = plan_archetype(look, index + attempt, "person", party, trial_count)[0]
                    built = layout_sheet(width, height, look, token, trial_kind, trial_count, party)
                    if built is None:
                        built = _fallback(width, height, token + 1000)
                    if built is None:
                        continue
                    name, rects, shapes = built
                    if rects in seen or len(shapes) != len(rects):
                        continue
                    seen.add(rects)
                    made = (rects, shapes, name)
                    break
                if made is None:
                    for step in range(12000):
                        token = base * 131 + step * 17
                        built = _fallback(width, height, token) if step % 2 == 0 else _fallback_pair(width, height, token)
                        if built is None:
                            continue
                        name, rects, shapes = built
                        if rects in seen or len(shapes) != len(rects):
                            continue
                        seen.add(rects)
                        made = (rects, shapes, name)
                        break
                if made is None:
                    raise RuntimeError(f"No archetype for {look} {event} {width}x{height} #{index}")
                ordered.append((made[0], made[1]))
                names.append(made[2])
    if len(ordered) != 1950:
        raise RuntimeError(f"Expected 1950 archetypes, got {len(ordered)}")
    _NAMES[(width, height)] = tuple(names)
    return tuple(ordered)


def archetype_at(width: int, height: int, code: int) -> str:
    styled_catalog(width, height)
    names = _NAMES.get((width, height)) or ()
    if 0 <= code < len(names):
        return names[code]
    return "fold_span"
