"""Drive 15×28 Candid Gambit pack fixtures — catalog metadata + slot counts.

Style family is **candid** (not candy).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PACK = ROOT / "fixtures" / "real_psd_pack"

EXPECTED_SLOTS = {
    "15x28-1_1": 1,
    "15x28-1_5": 4,
    "15x28-1_6": 9,
    "15x28-1_9": 14,
    "15x28-1_10": 5,
}


def test_catalog_candid_15x28_metadata():
    catalog = json.loads((PACK / "catalog.json").read_text())
    assert catalog["style_family"] == "candid"
    assert catalog["sheet_size"] == "15x28"
    assert catalog["resolution_dpi"] == 300
    assert catalog["bit_depth"] == 16
    assert catalog["color_mode"] == "RGB"
    assert catalog["template_count"] == 5
    assert catalog["slot_count_total"] == 33
    assert len(catalog["samples"]) == 5


def test_each_blueprint_needs_briefing_slots():
    for key, expected in EXPECTED_SLOTS.items():
        bp = json.loads((PACK / key / "blueprint.json").read_text())
        assert bp["style_family"] == "candid"
        assert bp["sheet_size"] == "15x28"
        assert bp["resolution_dpi"] == 300
        assert bp["bit_depth"] == 16
        assert bp["canvas"] == {"width": 8400, "height": 4500}
        slots = bp["slots"]
        assert len(slots) == expected, key
        for slot in slots:
            assert slot["instruction_text"] is None
            brief = slot["slot_brief"]
            assert brief["needs_briefing"] is True
            assert brief["source"] == "shape_frame"
            assert "must_include_roles" not in brief or not brief.get("must_include_roles")
            assert slot["bbox"]["w"] > 0 and slot["bbox"]["h"] > 0
            assert slot["bbox"]["x"] >= 0 and slot["bbox"]["y"] >= 0
