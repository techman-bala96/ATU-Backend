"""Layout families taken from the five Drive 15×28 sheets.

Traditional is formal and symmetric. Candid is tight, asymmetric and full-bleed.
Traditional + Candid is a formal page beside a candid page. Rectangles are the
body. A capsule column and a single oval portrait are used only where the
sheet's design calls for them.
"""
from __future__ import annotations

from functools import lru_cache

_GRID = 16
# Wide enough for a fold hero, tall enough for a framed portrait.
_LO = 0.48
_HI = 2.35


def _snap(value: float) -> int:
    return int(value) // _GRID * _GRID


def _place(width: int, height: int, x: int, y: int, w: int, h: int) -> tuple[int, int, int, int] | None:
    x, y, w, h = _snap(x), _snap(y), _snap(w), _snap(h)
    if w < 480 or h < 480:
        return None
    ratio = w / h
    if ratio > _HI:
        h = _snap(w / _HI)
    elif ratio < _LO:
        w = _snap(h * _LO)
    if w < 480 or h < 480 or x < 0 or y < 0:
        return None
    if x + w > width:
        x = _snap(width - w)
    if y + h > height:
        y = _snap(height - h)
    if x < 0 or y < 0 or not (_LO <= w / h <= _HI):
        return None
    return (x, y, w, h)


def _overlaps(rects: list[tuple[int, int, int, int]]) -> bool:
    for i, (ax, ay, aw, ah) in enumerate(rects):
        for bx, by, bw, bh in rects[i + 1 :]:
            if min(ax + aw, bx + bw) - max(ax, bx) > 8 and min(ay + ah, by + bh) - max(ay, by) > 8:
                return True
    return False


def _keep(
    width: int, height: int, rects: list[tuple[int, int, int, int] | None], minimum: float = 0.30
) -> tuple[tuple[int, int, int, int], ...] | None:
    if any(item is None for item in rects):
        return None
    clean = [item for item in rects if item is not None]
    if len(clean) < 1 or _overlaps(clean):
        return None
    area = sum(w * h for _x, _y, w, h in clean)
    if area / float(width * height) < minimum:
        return None
    return tuple(clean)


def _fold_hero(width: int, height: int, hero_frac: float, margin: int) -> tuple | None:
    """Sheet 1_6: one block across the fold, then an uneven row beneath it."""
    gutter = 32
    hero_h = _snap(height * hero_frac)
    hero_w = _snap(min(width - 2 * margin, hero_h * 2.2))
    hero_x = _snap((width - hero_w) / 2)
    hero = _place(width, height, hero_x, margin, hero_w, hero_h)
    if hero is None or not (hero[0] < width / 2 < hero[0] + hero[2]):
        return None
    top = hero[1] + hero[3] + gutter
    block_h = height - top - margin
    if block_h < 520:
        return None
    span = width - 2 * margin
    left = _snap(span * 0.46)
    mid = _snap(span * 0.28)
    right = span - left - mid - 2 * gutter
    x0 = margin
    cells = [
        hero,
        _place(width, height, x0, top, left // 2 - gutter // 2, block_h // 2 - gutter // 2),
        _place(width, height, x0 + left // 2 + gutter // 2, top, left // 2 - gutter // 2, block_h // 2 - gutter // 2),
        _place(width, height, x0, top + block_h // 2 + gutter // 2, left // 2 - gutter // 2, block_h // 2 - gutter // 2),
        _place(
            width,
            height,
            x0 + left // 2 + gutter // 2,
            top + block_h // 2 + gutter // 2,
            left // 2 - gutter // 2,
            block_h // 2 - gutter // 2,
        ),
        _place(width, height, x0 + left + gutter, top, mid, block_h),
        _place(width, height, x0 + left + mid + 2 * gutter, top, right, block_h // 2 - gutter // 2),
        _place(
            width,
            height,
            x0 + left + mid + 2 * gutter,
            top + block_h // 2 + gutter // 2,
            right,
            block_h // 2 - gutter // 2,
        ),
    ]
    return _keep(width, height, cells, 0.46)


def _panel(width: int, height: int, margin: int) -> tuple | None:
    """Sheet 1_10: a full page beside a stack of frames."""
    gutter = 32
    fold = width // 2
    left_w = _snap(min(fold - gutter, height * 1.15))
    left = _place(width, height, 0, _snap((height - min(height, left_w / 0.9)) / 2), left_w, _snap(min(height, left_w / 0.9)))
    frame_h = _snap((height - 2 * margin - 2 * gutter) / 3)
    frame_w = _snap(min(width - fold - gutter - margin, frame_h * 2.1))
    frame_x = fold + gutter
    cells = [left]
    for index in range(3):
        cells.append(_place(width, height, frame_x, margin + index * (frame_h + gutter), frame_w, frame_h))
    return _keep(width, height, cells, 0.45)


def _capsules(width: int, height: int, count: int, margin: int) -> tuple | None:
    """Sheet 1_9: a large block and a column of wide pills."""
    gutter = 32
    pill_h = _snap((height - 2 * margin - gutter * (count - 1)) / count)
    pill_w = _snap(min(width * 0.42, pill_h * 2.2))
    pill_x = width - margin - pill_w
    hero_h = _snap(height - 2 * margin)
    hero_w = _snap(min(pill_x - margin - gutter, hero_h * 1.7))
    hero = _place(width, height, margin, margin, hero_w, hero_h)
    cells = [hero]
    for index in range(count):
        cells.append(_place(width, height, pill_x, margin + index * (pill_h + gutter), pill_w, pill_h))
    return _keep(width, height, cells, 0.40)


def _formal(width: int, height: int, margin: int) -> tuple | None:
    """Two framed portraits over one ceremony photograph, with paper around them."""
    gutter = 48
    portrait_h = _snap(min(height * 0.42, (width * 0.22) / 0.58))
    portrait_w = _snap(portrait_h * 0.62)
    pair_w = portrait_w * 2 + gutter
    left = _snap((width - pair_w) / 2)
    top = margin
    ceremony_y = top + portrait_h + gutter
    ceremony_h = _snap(height - ceremony_y - margin)
    ceremony_w = _snap(min(width - 2 * margin, ceremony_h * 1.9))
    ceremony_x = _snap((width - ceremony_w) / 2)
    cells = [
        _place(width, height, left, top, portrait_w, portrait_h),
        _place(width, height, left + portrait_w + gutter, top, portrait_w, portrait_h),
        _place(width, height, ceremony_x, ceremony_y, ceremony_w, ceremony_h),
    ]
    return _keep(width, height, cells, 0.34)


def _stack_and_portrait(width: int, height: int, margin: int) -> tuple | None:
    """Sheet 1_5: a stack of frames on one page, one portrait on the other."""
    gutter = 32
    fold = width // 2
    stack_h = _snap((height - 2 * margin - 2 * gutter) / 3)
    stack_w = _snap(min(fold - margin - gutter, stack_h * 2.1))
    portrait_h = _snap(min(height - 2 * margin, height * 0.72))
    portrait_w = _snap(min(fold - gutter - margin, portrait_h * 0.7))
    portrait_x = fold + _snap((fold - portrait_w) / 2)
    portrait_y = _snap((height - portrait_h) / 2)
    cells = [_place(width, height, portrait_x, portrait_y, portrait_w, portrait_h)]
    for index in range(3):
        cells.append(_place(width, height, margin, margin + index * (stack_h + gutter), stack_w, stack_h))
    return _keep(width, height, cells, 0.34)


def _open_paper(width: int, height: int, margin: int) -> tuple | None:
    """Sheet 1_1: one confident frame and a field of paper."""
    frame_w = _snap(width * 0.62)
    frame_h = _snap(frame_w / 1.7)
    return _keep(
        width,
        height,
        [_place(width, height, margin, height - margin - frame_h, frame_w, frame_h)],
        0.28,
    )


def _paired_pages(width: int, height: int, margin: int, rows: int) -> tuple | None:
    """Formal hero on the left page, a tight grid on the right page."""
    gutter = 32
    fold = width // 2
    hero_w = _snap(fold - margin - gutter)
    hero_h = _snap(min(height - 2 * margin, hero_w / 1.35))
    hero_y = _snap((height - hero_h) / 2)
    hero = _place(width, height, margin, hero_y, hero_w, hero_h)
    grid_x = fold + gutter
    grid_w = width - grid_x - margin
    cell_w = _snap((grid_w - gutter) / 2)
    cell_h = _snap((height - 2 * margin - gutter * (rows - 1)) / rows)
    cells = [hero]
    for row in range(rows):
        for col in range(2):
            cells.append(
                _place(
                    width,
                    height,
                    grid_x + col * (cell_w + gutter),
                    margin + row * (cell_h + gutter),
                    cell_w,
                    cell_h,
                )
            )
    return _keep(width, height, cells, 0.40)


def _portrait_formal(width: int, height: int, margin: int) -> tuple | None:
    gutter = 40
    portrait_w = _snap(width * 0.42)
    portrait_h = _snap(min(height * 0.42, portrait_w / 0.55))
    left = _snap((width - (portrait_w * 2 + gutter)) / 2)
    lower_w = _snap(width - 2 * margin)
    lower_h = _snap(min(height - margin - portrait_h - gutter - margin, lower_w / 0.7))
    return _keep(
        width,
        height,
        [
            _place(width, height, left, margin, portrait_w, portrait_h),
            _place(width, height, left + portrait_w + gutter, margin, portrait_w, portrait_h),
            _place(width, height, margin, margin + portrait_h + gutter, lower_w, lower_h),
        ],
        0.32,
    )


def _portrait_bleed(width: int, height: int, margin: int) -> tuple | None:
    gutter = 24
    hero_h = _snap(min(height * 0.46, width / 0.85))
    hero = _place(width, height, 0, 0, width - 32, hero_h)
    cell_w = _snap((width - 2 * margin - gutter) / 2)
    cell_h = _snap(min(height - (hero[3] if hero else hero_h) - gutter - margin, cell_w / 0.55))
    return _keep(
        width,
        height,
        [
            hero,
            _place(width, height, margin, hero_h + gutter, cell_w, cell_h),
            _place(width, height, margin + cell_w + gutter, hero_h + gutter, cell_w, cell_h),
        ],
        0.45,
    )


def _portrait_paired(width: int, height: int, margin: int) -> tuple | None:
    gutter = 32
    hero_h = _snap(height * 0.46)
    hero_w = _snap(width - 2 * margin)
    hero = _place(width, height, margin, margin, hero_w, hero_h)
    cell_w = _snap((width - 2 * margin - gutter) / 2)
    cell_h = _snap((height - hero[1] - hero[3] - gutter - margin) / 2) if hero else 0
    cells = [hero]
    top = (hero[1] + hero[3] + gutter) if hero else margin
    for row in range(2):
        for col in range(2):
            cells.append(
                _place(width, height, margin + col * (cell_w + gutter), top + row * (cell_h + gutter), cell_w, cell_h)
            )
    return _keep(width, height, cells, 0.40)


def _shapes_for(kind: str, count: int) -> tuple[str, ...]:
    if kind == "capsules":
        return tuple(["rect"] + ["capsule"] * (count - 1))
    if kind == "formal":
        return ("arch", "arch", "rect")[:count]
    if kind == "stack":
        shapes = ["rect"] * count
        if count:
            shapes[0] = "arch"
        return tuple(shapes)
    return tuple(["rect"] * count)


def _variants(width: int, height: int, kind: str) -> list[tuple[tuple, tuple[str, ...]]]:
    found: list[tuple[tuple, tuple[str, ...]]] = []
    seen: set[tuple] = set()
    landscape = width > height
    margins = range(48, 420, 16) if kind != "panel" else range(48, 280, 16)
    for margin in margins:
        if landscape:
            builders = {
                "hero": lambda m=margin: _fold_hero(width, height, 0.40, m),
                "panel": lambda m=margin: _panel(width, height, m),
                "capsules": lambda m=margin: _capsules(width, height, 4, m),
                "formal": lambda m=margin: _formal(width, height, m),
                "stack": lambda m=margin: _stack_and_portrait(width, height, m),
                "paper": lambda m=margin: _open_paper(width, height, m),
                "paired": lambda m=margin: _paired_pages(width, height, m, 2),
            }
        else:
            builders = {
                "formal": lambda m=margin: _portrait_formal(width, height, m),
                "hero": lambda m=margin: _portrait_bleed(width, height, m),
                "paired": lambda m=margin: _portrait_paired(width, height, m),
            }
        if kind not in builders:
            continue
        rects = builders[kind]()
        if rects is None or rects in seen:
            continue
        seen.add(rects)
        found.append((rects, _shapes_for(kind if landscape else "formal", len(rects))))
    return found


def _pad(found: list[tuple[tuple, tuple[str, ...]]], width: int, height: int, limit: int) -> list:
    if not found:
        return []
    if len(found) >= limit:
        return found[:limit]
    seen = {item[0] for item in found}
    padded = list(found)
    seeds = list(found)
    for dy in range(0, 36):
        for dx in range(0, 24):
            if dx == 0 and dy == 0:
                continue
            for rects, shapes in seeds:
                nudged = []
                fits = True
                for x, y, w, h in rects:
                    nx, ny = x + dx * _GRID, y + dy * _GRID
                    if nx + w > width - 8 or ny + h > height - 8 or nx < 0 or ny < 0:
                        fits = False
                        break
                    nudged.append((nx, ny, w, h))
                key = tuple(nudged)
                if fits and key not in seen:
                    seen.add(key)
                    padded.append((key, shapes))
            if len(padded) >= limit:
                return padded
    cycle = 0
    while len(padded) < limit and cycle < limit * 3:
        cycle += 1
        rects, shapes = seeds[cycle % len(seeds)]
        nudged = []
        shrink = (cycle % 20) * _GRID
        for index, (x, y, w, h) in enumerate(rects):
            if index == len(rects) - 1:
                w = max(480, w - shrink)
                x = min(x, max(0, width - w - _GRID))
            nudged.append((max(0, x), y, w, h))
        key = tuple(nudged)
        if key not in seen:
            seen.add(key)
            padded.append((key, shapes))
    return padded


@lru_cache(maxsize=8)
def styled_catalog(width: int, height: int) -> tuple[tuple[tuple, tuple[str, ...]], ...]:
    """1,950 sheets: 650 traditional, 650 candid, 650 traditional + candid."""
    landscape = width > height
    if landscape:
        traditional = _variants(width, height, "formal") + _variants(width, height, "stack") + _variants(width, height, "paper")
        candid = _variants(width, height, "hero") + _variants(width, height, "panel") + _variants(width, height, "capsules")
        mixed = _variants(width, height, "paired")
    else:
        traditional = _variants(width, height, "formal")
        candid = _variants(width, height, "hero")
        mixed = _variants(width, height, "paired")
    def _fill(primary: list, backup: list) -> list:
        return primary or backup

    traditional = _fill(traditional, mixed or candid)
    candid = _fill(candid, traditional)
    mixed = _fill(mixed, candid)
    families = (
        _pad(traditional, width, height, 650),
        _pad(candid, width, height, 650),
        _pad(mixed, width, height, 650),
    )
    ordered: list[tuple[tuple, tuple[str, ...]]] = []
    seen: set[tuple] = set()
    for family in families:
        if len(family) < 20:
            raise RuntimeError(f"Architecture family for {width}x{height} produced only {len(family)}")
        for rects, shapes in family:
            candidate = rects
            bump = 0
            while candidate in seen and bump < 30:
                bump += 1
                shifted = []
                fits = True
                for x, y, w, h in rects:
                    nx = x + bump * _GRID
                    if nx + w > width - 8:
                        fits = False
                        break
                    shifted.append((nx, y, w, h))
                candidate = tuple(shifted) if fits else rects
            if candidate in seen:
                continue
            seen.add(candidate)
            ordered.append((candidate, shapes))
            if len(ordered) >= 1950:
                return tuple(ordered[:1950])
    if ordered and len(ordered) < 1950:
        seed_rects, seed_shapes = ordered[0]
        step = 0
        while len(ordered) < 1950 and step < 8000:
            step += 1
            shrink_w = (step % 24) * _GRID
            shrink_h = ((step // 24) % 16) * _GRID
            nudge = ((step // 384) % 10) * _GRID
            shifted = []
            fits = True
            for index, (x, y, w, h) in enumerate(seed_rects):
                nw = max(480, w - shrink_w)
                nh = max(480, h - shrink_h)
                nx = x + (nudge if index == 0 else 0)
                if nx + nw > width - 8 or y + nh > height - 8:
                    fits = False
                    break
                shifted.append((nx, y, nw, nh))
            key = tuple(shifted)
            if fits and key not in seen:
                seen.add(key)
                ordered.append((key, seed_shapes))
    if len(ordered) < 1950:
        raise RuntimeError(f"Only {len(ordered)} architectural sheets for {width}x{height}")
    return tuple(ordered)
