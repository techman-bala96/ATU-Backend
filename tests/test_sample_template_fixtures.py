"""SAMPLE template fixtures expose atu-slot-brief-v1 for AGI."""
from __future__ import annotations

import json
from pathlib import Path

from app.schemas import BlueprintData, SlotBrief

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sample_templates"

REQUIRED = {
    "wedding",
    "reception",
    "engagement",
    "baby_shower",
    "valaikappu",
    "birthday",
    "corporate",
}


def test_sample_blueprints_validate_against_schema():
    for key in REQUIRED:
        raw = json.loads((FIXTURES / key / "blueprint.json").read_text())
        bp = BlueprintData.model_validate(raw)
        assert bp.instruction_convention_version == "atu-slot-brief-v1"
        assert len(bp.slots) >= 3
        for slot in bp.slots:
            assert slot.instruction_text
            assert slot.slot_brief is not None
            brief = SlotBrief.model_validate(slot.slot_brief.model_dump())
            assert brief.scene_type or brief.must_include_roles


def test_layer_name_manifests_present():
    for key in REQUIRED:
        path = FIXTURES / key / "psd_layer_names.txt"
        assert path.exists()
        lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
        assert len(lines) >= 3
        assert any(ln.startswith("slot-") for ln in lines)


def test_stable_template_ids_match_catalog():
    catalog = json.loads((FIXTURES / "catalog.json").read_text())
    by_key = {s["key"]: s for s in catalog["samples"]}
    for key in REQUIRED:
        meta = json.loads((FIXTURES / key / "meta.json").read_text())
        assert meta["id"] == by_key[key]["id"]
