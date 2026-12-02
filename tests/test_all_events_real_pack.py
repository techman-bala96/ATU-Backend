"""All-events Traditional|Candid expansion of Drive 15×28 geometries."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.real_psd_pack.expand import (
    EXPECTED_SLOTS,
    GEOMETRY_KEYS,
    STYLE_FAMILIES,
    build_all_events_catalog,
    clone_blueprint_for,
    resolve_template_id,
)
from app.template_library.events import EVENT_KEYS
from app.template_library.generator import generate_template
from app.template_library.layouts import style_family_for


def test_style_families_are_traditional_and_candid():
    assert STYLE_FAMILIES == ("candid", "traditional") or set(STYLE_FAMILIES) == {
        "candid",
        "traditional",
    }
    assert "candy" not in STYLE_FAMILIES


def test_all_events_catalog_counts():
    catalog = build_all_events_catalog()
    assert set(catalog["events"]) == set(EVENT_KEYS)
    assert set(catalog["style_families"]) == {"candid", "traditional"}
    # 13 events × 2 families × 5 geometries
    assert catalog["template_count"] == len(EVENT_KEYS) * 2 * len(GEOMETRY_KEYS)
    assert catalog["slot_count_total"] == len(EVENT_KEYS) * 2 * sum(EXPECTED_SLOTS.values())
    for event in EVENT_KEYS:
        for family in ("traditional", "candid"):
            cell = catalog["matrix"][event][family]["15x28"]
            assert cell["templates"] == 5
            assert cell["slots"] == 33
            assert cell["resolution_dpi"] == 300
            assert cell["bit_depth"] == 16


def test_wedding_candid_preserves_original_ids():
    catalog = build_all_events_catalog()
    base = json.loads((ROOT / "fixtures/real_psd_pack/catalog.json").read_text())
    by_key = {s["key"]: s["id"] for s in base["samples"]}
    for sample in catalog["samples"]:
        if sample["event_type"] == "wedding" and sample["style_family"] == "candid":
            assert sample["id"] == by_key[sample["geometry_key"]]
            assert sample["preserves_original_id"] is True
        else:
            assert sample["id"] != by_key[sample["geometry_key"]] or sample[
                "geometry_key"
            ] not in by_key


def test_clone_keeps_needs_briefing_no_invented_roles():
    for event in ("birthday", "upanayanam", "corporate"):
        for family in STYLE_FAMILIES:
            bp = clone_blueprint_for("15x28-1_9", event, family)
            assert bp["event_type"] == event
            assert bp["style_family"] == family
            assert bp["sheet_size"] == "15x28"
            assert bp["bit_depth"] == 16
            assert len(bp["slots"]) == 14
            for slot in bp["slots"]:
                assert slot["instruction_text"] is None
                assert slot["slot_brief"]["needs_briefing"] is True
                assert not slot["slot_brief"].get("must_include_roles")


def test_ids_stable_and_unique():
    ids = set()
    for event in EVENT_KEYS:
        for family in STYLE_FAMILIES:
            for key in GEOMETRY_KEYS:
                tid = resolve_template_id(event, family, key)
                assert tid not in ids
                ids.add(tid)
    assert len(ids) == len(EVENT_KEYS) * len(STYLE_FAMILIES) * len(GEOMETRY_KEYS)


def test_library_assigns_style_family_traditional_or_candid():
    bp = generate_template(__import__("app.template_library.events", fromlist=["EVENT_PACKS"]).EVENT_PACKS["wedding"], 1)
    assert bp.style_family in {"traditional", "candid"}
    assert style_family_for("Traditional Gold") == "traditional"
    assert style_family_for("Candid Lifestyle") == "candid"
    assert style_family_for("Modern Minimal") == "candid"
