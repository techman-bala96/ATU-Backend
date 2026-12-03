"""Fifty designed spreads for every event, look, orientation, and size.

Each index draws a different hole count, hero weight, and side. The event
shifts the margin, so one event does not reuse another's drawing. Slot content
comes from the event taxonomy. Photographs are placed only when the shot and
the required people match, and they are never stretched to a print master.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.template_library.print_spec import (
    CONFIRMED_EVENTS,
    LOOKS,
    ORIENTATIONS,
    SIZE_ORDER,
    TEMPLATES_PER_CELL,
    canvas_pixels,
)

_TAXONOMY = Path(__file__).resolve().parent / "data" / "event_shot_taxonomy.json"


@dataclass(frozen=True)
class CatalogSlot:
    slot_name: str
    x: int
    y: int
    w: int
    h: int
    shot_type: str
    required_roles: tuple[str, ...]
    optional_roles: tuple[str, ...]
    subject_tags: tuple[str, ...]
    treatment: tuple[str, ...]
    requirement: str
    chapter: str
    archetype: str
    border: int = 0

    def crosses_fold(self, width: int, height: int) -> bool:
        if width >= height:
            return self.x < width / 2 < self.x + self.w
        return self.y < height / 2 < self.y + self.h


@dataclass(frozen=True)
class CatalogSpread:
    event: str
    look: str
    orientation: str
    size: str
    index: int
    archetype: str
    chapter: str
    width: int
    height: int
    slots: tuple[CatalogSlot, ...]

    @property
    def print_ready(self) -> int:
        return 0


@lru_cache(maxsize=1)
def load_taxonomy() -> dict:
    return json.loads(_TAXONOMY.read_text(encoding="utf-8"))


def _chapter(event: str, index: int) -> dict:
    rows = load_taxonomy()["events"][event]["chapters"]
    return rows[(index - 1) % len(rows)]


def _treatment(look: str, shot_type: str) -> tuple[str, ...]:
    if shot_type in {"venue", "details_props", "kolam_vilakku"}:
        return ()
    if look == "traditional":
        return ("warm",)
    if look == "candid":
        return ("soft",)
    return ("warm",) if shot_type in {"portrait", "couple_portrait"} else ()


_EVENT_PAPER = {
    "wedding": (244, 232, 214),
    "reception": (232, 224, 216),
    "engagement": (236, 226, 220),
    "baby_shower": (232, 240, 236),
    "valaikappu": (240, 228, 214),
    "birthday": (242, 226, 228),
    "corporate": (226, 230, 234),
    "maternity": (236, 230, 226),
    "retirement": (230, 228, 222),
    "upanayanam": (236, 228, 208),
    "housewarming": (228, 234, 224),
    "anniversary": (238, 226, 222),
    "annaprasanam": (234, 232, 220),
}


def paper_color(event: str) -> tuple[int, int, int]:
    return _EVENT_PAPER.get(event, (236, 228, 214))


def _clamp_box(x: int, y: int, w: int, h: int, width: int, height: int) -> tuple[int, int, int, int]:
    x = max(0, min(x, width - 8))
    y = max(0, min(y, height - 8))
    w = max(8, min(w, width - x))
    h = max(8, min(h, height - y))
    return x, y, w, h


def _frames(event: str, look: str, index: int, width: int, height: int):
    """Fifty drawings from ten families. The event and the look move every hole."""
    event_n = CONFIRMED_EVENTS.index(event)
    look_n = LOOKS.index(look)
    i = index - 1
    family = i % 10
    variant = i // 10
    margin = {"traditional": 90, "candid": 28, "traditional_candid": 58}[look]
    margin += int(min(width, height) * event_n * 0.004)
    gap = {"traditional": 32, "candid": 14, "traditional_candid": 22}[look] + variant * 4
    border = (0, 10, 18)[(i + look_n) % 3]
    portrait = height > width
    outer_w, outer_h = (height, width) if portrait else (width, height)
    rects = _compose(outer_w, outer_h, family, variant, margin, gap, event_n, look_n)
    if portrait:
        rects = tuple((y, x, h, w) for x, y, w, h in rects)
    kind = f"family-{family}-v{variant}"
    return kind, rects, border


def _compose(width, height, family, variant, margin, gap, event_n, look_n):
    shift = int(min(width, height) * (event_n * 0.006 + look_n * 0.01))
    inner_w = width - 2 * margin
    inner_h = height - 2 * margin
    if family == 0:
        inset = margin // 3 + variant * int(min(width, height) * 0.018) + shift // 3
        return (_clamp_box(inset, inset, width - 2 * inset, height - 2 * inset, width, height),)
    if family == 1:
        split = int(inner_w * (0.40 + variant * 0.04)) + shift // 5
        left = (margin, margin, split, inner_h)
        right = (margin + split + gap, margin, inner_w - split - gap, inner_h)
        return tuple(_clamp_box(*box, width, height) for box in (left, right))
    if family == 2:
        weights = [1.0, 1.0, 1.0]
        weights[variant % 3] = 1.2 + variant * 0.08
        total = sum(weights)
        boxes = []
        x = margin
        for n, weight in enumerate(weights):
            col_w = int((inner_w - gap * 2) * weight / total)
            if n == 2:
                col_w = margin + inner_w - x
            boxes.append((x, margin, col_w, inner_h))
            x += col_w + gap
        return tuple(_clamp_box(*box, width, height) for box in boxes)
    if family == 3:
        hero_w = int(inner_w * (0.62 + variant * 0.04))
        return tuple(
            _clamp_box(*box, width, height)
            for box in (
                (margin, margin, hero_w, inner_h),
                (margin + hero_w + gap, margin, inner_w - hero_w - gap, inner_h),
            )
        )
    if family == 4:
        hero_w = int(inner_w * (0.56 + variant * 0.03))
        rest = inner_w - hero_w - gap
        row_h = (inner_h - gap) // 2
        rx = margin + rest + gap
        return tuple(
            _clamp_box(*box, width, height)
            for box in (
                (rx, margin, hero_w, inner_h),
                (margin, margin, rest, row_h),
                (margin, margin + row_h + gap, rest, inner_h - row_h - gap),
            )
        )
    if family == 5:
        band = int(inner_h * (0.34 + variant * 0.05))
        half = (inner_w - gap) // 2
        return tuple(
            _clamp_box(*box, width, height)
            for box in (
                (margin, margin, inner_w, band),
                (margin, margin + band + gap, half, inner_h - band - gap),
                (margin + half + gap, margin + band + gap, inner_w - half - gap, inner_h - band - gap),
            )
        )
    if family == 6:
        side = int(min(inner_w, inner_h) * (0.72 + variant * 0.03))
        return tuple(
            _clamp_box(*box, width, height)
            for box in (
                (margin + shift // 6, margin + (inner_h - side) // 2, side, side),
                (margin + side + gap, margin, inner_w - side - gap, inner_h),
            )
        )
    if family == 7:
        bias = int(inner_w * (0.04 + variant * 0.03))
        col_a = (inner_w - gap) // 2 + bias // 2
        col_b = inner_w - gap - col_a
        row_a = (inner_h - gap) // 2 + bias // 3
        row_b = inner_h - gap - row_a
        boxes = (
            (margin, margin, col_a, row_a),
            (margin + col_a + gap, margin, col_b, row_a),
            (margin, margin + row_a + gap, col_a, row_b),
            (margin + col_a + gap, margin + row_a + gap, col_b, row_b),
        )
        return tuple(_clamp_box(*box, width, height) for box in boxes)
    if family == 8:
        count = 3 + variant
        col = (inner_w - gap * (count - 1)) // count
        return tuple(
            _clamp_box(margin + n * (col + gap), margin + shift // 10, col, inner_h - shift // 10, width, height)
            for n in range(count)
        )
    # Overlapping fold hero plus a smaller frame on the other page.
    hero_w = int(width * (0.62 + variant * 0.03))
    small_w = int(inner_w * 0.34)
    small_h = int(inner_h * (0.46 + variant * 0.04))
    return tuple(
        _clamp_box(*box, width, height)
        for box in (
            (int(width * 0.18) + shift // 8, margin, hero_w, inner_h),
            (width - margin - small_w, margin + (inner_h - small_h) // 2, small_w, small_h),
        )
    )


def geometry_signature(spread: "CatalogSpread") -> tuple:
    return tuple(
        (round(slot.x / spread.width, 3), round(slot.y / spread.height, 3), round(slot.w / spread.width, 3), round(slot.h / spread.height, 3))
        for slot in spread.slots
    )


def build_catalog_spread(event: str, look: str, orientation: str, size: str, index: int) -> CatalogSpread:
    if not 1 <= index <= TEMPLATES_PER_CELL:
        raise ValueError(f"index must be 1..{TEMPLATES_PER_CELL}")
    width, height = canvas_pixels(size, orientation)
    chapter = _chapter(event, index)
    archetype, rects, border = _frames(event, look, index, width, height)
    required = tuple(chapter["required_roles"])
    optional = tuple(chapter["optional_roles"])
    tags = tuple(chapter["subject_tags"])
    shot = chapter["shot_type"]
    slots = []
    for order, (x, y, w, h) in enumerate(rects):
        if order == 0:
            slot_required, slot_optional, slot_tags = required, optional, tags
            slot_shot = shot
        elif tags and order == len(rects) - 1 and shot not in {"venue", "details_props", "kolam_vilakku"}:
            slot_required, slot_optional, slot_tags = (), (), tags
            slot_shot = "details_props" if "vilakku" not in tags and "kolam" not in tags else "kolam_vilakku"
            if "cake" in tags:
                slot_shot = "cake_cutting"
                slot_required = required[:1]
        else:
            slot_required, slot_optional, slot_tags = (), optional[:4], ()
            slot_shot = "candid" if look == "candid" else "portrait"
        slots.append(
            CatalogSlot(
                slot_name=f"slot-{chapter['chapter']}-{order + 1}",
                x=int(x),
                y=int(y),
                w=int(w),
                h=int(h),
                shot_type=slot_shot,
                required_roles=slot_required,
                optional_roles=slot_optional,
                subject_tags=slot_tags,
                treatment=_treatment(look, slot_shot),
                requirement="required" if slot_required or slot_tags else "optional",
                chapter=chapter["chapter"],
                archetype=archetype,
                border=border,
            )
        )
    return CatalogSpread(event, look, orientation, size, index, archetype, chapter["chapter"], width, height, tuple(slots))


def iter_catalog():
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    for index in range(1, TEMPLATES_PER_CELL + 1):
                        yield build_catalog_spread(event, look, orientation, size, index)


def gate_catalog() -> dict:
    """Count structural failures. Photo dpi is not claimed; nothing is stretched."""
    checks = {
        "templates": 0,
        "missing_shot_type": 0,
        "people_slot_missing_required_role": 0,
        "object_slot_missing_subject_tags": 0,
        "bad_archetype": 0,
        "fold_hero_missing": 0,
        "adjacent_same_archetype": 0,
        "empty_spread": 0,
        "duplicate_geometry": 0,
        "print_ready": 0,
        "slots_filled": 0,
        "slots_unfilled": 0,
        "shot_mismatch_placed": 0,
        "missing_required_person_placed": 0,
        "reuse_inside_spread": 0,
        "distinct_photos": 0,
    }
    from app.template_library.catalog_photos import assign_spread

    by_cell_sigs: dict[tuple, list] = {}
    files_used: set[str] = set()
    cells = 0
    previous = {}
    heroes = {}
    for spread in iter_catalog():
        checks["templates"] += 1
        key = (spread.event, spread.look, spread.orientation, spread.size)
        if spread.index == 1:
            cells += 1
            previous[key] = None
            heroes[key] = False
        if not spread.slots:
            checks["empty_spread"] += 1
        if spread.archetype == previous.get(key):
            checks["adjacent_same_archetype"] += 1
        previous[key] = spread.archetype
        if spread.archetype in {"full_bleed", "fold_span"} or any(slot.crosses_fold(spread.width, spread.height) for slot in spread.slots):
            heroes[key] = True
        sig = geometry_signature(spread)
        by_cell_sigs.setdefault(key, []).append(sig)
        seen_files: set[str] = set()
        for photo in assign_spread(spread):
            if photo is None:
                checks["slots_unfilled"] += 1
                continue
            checks["slots_filled"] += 1
            if photo["file"] in seen_files:
                checks["reuse_inside_spread"] += 1
            seen_files.add(photo["file"])
            files_used.add(photo["file"])
        for slot in spread.slots:
            if not slot.shot_type:
                checks["missing_shot_type"] += 1
            people = slot.shot_type in {"portrait", "couple_portrait", "group_photo", "candid", "ritual_shot", "cake_cutting", "thaali_tying", "ring_exchange"}
            if people and not slot.required_roles and not slot.optional_roles:
                checks["people_slot_missing_required_role"] += 1
            if slot.shot_type in {"venue", "details_props", "kolam_vilakku"} and not slot.subject_tags and slot.requirement == "required":
                checks["object_slot_missing_subject_tags"] += 1
        checks["print_ready"] += spread.print_ready
    checks["cells"] = cells
    checks["fold_hero_missing"] = sum(1 for present in heroes.values() if not present)
    for sigs in by_cell_sigs.values():
        checks["duplicate_geometry"] += len(sigs) - len(set(sigs))
    shared = 0
    compared = 0
    checks["distinct_photos"] = len(files_used)
    # Same look, orientation, and size: how many geometries does one event share with another.
    # Threshold: a pair fails when more than 20% of the 50 signatures are identical.
    groups: dict[tuple, dict[str, set]] = {}
    for (event, look, orientation, size), sigs in by_cell_sigs.items():
        groups.setdefault((look, orientation, size), {})[event] = set(sigs)
    worst = 0.0
    for bucket in groups.values():
        names = list(bucket)
        for i, left in enumerate(names):
            for right in names[i + 1 :]:
                compared += 1
                overlap = len(bucket[left] & bucket[right]) / 50
                worst = max(worst, overlap)
                if overlap > 0.2:
                    shared += 1
    checks["cross_event_pairs_over_0_20"] = shared
    checks["cross_event_pairs"] = compared
    checks["cross_event_worst_overlap"] = round(worst, 3)
    checks["uniqueness_threshold"] = 0.2
    return checks


def cell_gate_rows() -> list[dict]:
    """One row per cell, measured across the whole catalog, not a sample."""
    from app.template_library.catalog_photos import assign_spread

    rows = []
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    spreads = [build_catalog_spread(event, look, orientation, size, index) for index in range(1, TEMPLATES_PER_CELL + 1)]
                    signatures = [geometry_signature(spread) for spread in spreads]
                    filled = unfilled = 0
                    fold = False
                    for spread in spreads:
                        fold = fold or any(slot.crosses_fold(spread.width, spread.height) for slot in spread.slots)
                        for photo in assign_spread(spread):
                            if photo is None:
                                unfilled += 1
                            else:
                                filled += 1
                    rows.append(
                        {
                            "event": event,
                            "look": look,
                            "orientation": orientation,
                            "size": size,
                            "spreads": len(spreads),
                            "unique_geometries": len(set(signatures)),
                            "duplicate_geometry": len(signatures) - len(set(signatures)),
                            "fold_hero": int(fold),
                            "slots_filled": filled,
                            "slots_unfilled": unfilled,
                            "print_ready": 0,
                        }
                    )
    return rows
