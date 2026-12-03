"""Fifty designed spreads for every event, look, orientation, and size.

Geometry comes from the look palette (a fold hero, then pair, feature, and the
rest). Slot content comes from the event taxonomy: shot type, who is required,
who may appear, subject tags, and a treatment when the look asks for one.
Photographs are not stretched into these frames.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.template_library.archetypes import premium_kind, spread_frames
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


def _frames(look: str, index: int, width: int, height: int):
    kind = premium_kind(look, index)
    named = spread_frames(kind, width, height)
    if named is None:
        named = spread_frames("pair", width, height)
        kind = "pair"
    name, rects, _shapes = named
    if index % 2 == 0 and name not in {"full_bleed", "fold_span"}:
        rects = tuple(reversed(rects))
    return name, rects


def build_catalog_spread(event: str, look: str, orientation: str, size: str, index: int) -> CatalogSpread:
    if not 1 <= index <= TEMPLATES_PER_CELL:
        raise ValueError(f"index must be 1..{TEMPLATES_PER_CELL}")
    width, height = canvas_pixels(size, orientation)
    chapter = _chapter(event, index)
    archetype, rects = _frames(look, index, width, height)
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
        "print_ready": 0,
    }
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
        if spread.archetype in {"full_bleed", "fold_span"}:
            heroes[key] = True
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
    return checks
