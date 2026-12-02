"""Template library: ≥50 multi-sheet blueprints per event with rich slot_brief."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.schemas import BlueprintData, SlotBrief
from app.template_library.events import EVENT_KEYS, EVENT_PACKS, TEMPLATES_PER_EVENT
from app.template_library.generator import (
    generate_event_library,
    generate_template,
    library_template_id,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "template_library"

# SAMPLE ids must never collide with library uuid5 ids.
SAMPLE_IDS = {
    "a1111111-1111-4111-8111-111111111101",
    "a1111111-1111-4111-8111-111111111102",
    "a1111111-1111-4111-8111-111111111103",
    "a1111111-1111-4111-8111-111111111104",
    "a1111111-1111-4111-8111-111111111105",
    "a1111111-1111-4111-8111-111111111106",
    "a1111111-1111-4111-8111-111111111107",
}

PRIMARY_EVENTS = (
    "wedding",
    "reception",
    "engagement",
    "baby_shower",
    "valaikappu",
    "birthday",
    "corporate",
)


def test_library_ids_do_not_collide_with_samples():
    for key in EVENT_KEYS:
        for i in range(1, TEMPLATES_PER_EVENT + 1):
            tid = library_template_id(key, i)
            assert tid not in SAMPLE_IDS
            assert tid != library_template_id(key, i + 1)


def test_generate_one_wedding_has_sheets_and_briefs():
    pack = EVENT_PACKS["wedding"]
    bp = generate_template(pack, 1)
    assert bp.instruction_convention_version == "atu-slot-brief-v1"
    assert bp.sheet_count and bp.sheet_count >= 8
    assert len(bp.sheets) == bp.sheet_count
    assert len(bp.slots) >= 8
    kinds = {s.sheet_kind for s in bp.sheets}
    assert "cover" in kinds
    assert "flyleaf" in kinds
    assert "closing" in kinds
    assert kinds & {"transparent", "acetate"}
    assert any(s.sheet_kind == "chapter" for s in bp.sheets) or any(
        s.specialty for s in bp.sheets
    )
    coupleish = 0
    for slot in bp.slots:
        assert slot.instruction_text
        assert slot.slot_brief is not None
        brief = SlotBrief.model_validate(slot.slot_brief.model_dump())
        assert brief.sheet_index is not None
        assert brief.sheet_kind
        assert brief.source == "template_library_generator"
        if brief.min_faces == 2 and brief.max_faces == 2:
            coupleish += 1
    assert coupleish >= 1


@pytest.mark.parametrize("event_key", PRIMARY_EVENTS)
def test_each_primary_event_generates_fifty(event_key: str):
    items = generate_event_library(event_key, count=TEMPLATES_PER_EVENT)
    assert len(items) >= 50
    for bp in items:
        BlueprintData.model_validate(bp.model_dump())
        assert len(bp.sheets) >= 8
        assert all(s.instruction_text for s in bp.slots)
        assert all(s.slot_brief and s.slot_brief.must_include_roles is not None for s in bp.slots)


def test_all_event_keys_have_packs():
    for key in EVENT_KEYS:
        pack = EVENT_PACKS[key]
        assert pack.scenes
        assert pack.chapters
        assert pack.principals


@pytest.mark.skipif(not (FIXTURES / "catalog.json").exists(), reason="fixtures not generated yet")
def test_materialized_catalog_meets_quota():
    catalog = json.loads((FIXTURES / "catalog.json").read_text())
    assert catalog["totals"]["templates"] >= 50 * len(PRIMARY_EVENTS)
    for key in PRIMARY_EVENTS:
        assert catalog["events"][key]["template_count"] >= 50
    # Spot-check committed examples (full trees are generated on demand)
    examples = FIXTURES / "_examples"
    if examples.exists():
        for key in PRIMARY_EVENTS:
            raw = json.loads((examples / key / "blueprint.json").read_text())
            bp = BlueprintData.model_validate(raw)
            assert bp.sheets
            assert bp.slots
            assert bp.event_type

