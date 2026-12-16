"""Slot layer info: placing / rule / edit typed into slot layer names."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.slot_layer_info import (  # noqa: E402
    build_info,
    format_layer_name,
    parse_layer_info,
    roles_for_event,
    split_layer_name,
)

GOLDEN = Path(__file__).resolve().parent / "fixtures" / "slot_layer_info_golden.json"


def golden_names() -> list[tuple[str, str, str]]:
    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    return [(slot_id, base, info) for slot_id, (base, info) in data.items()]


def test_golden_has_38_slots():
    assert len(golden_names()) == 38


@pytest.mark.parametrize("slot_id,base,info", golden_names())
def test_golden_slot_strings_parse_and_round_trip(slot_id, base, info):
    parsed = parse_layer_info(f"{base} || {info}", event="wedding")
    assert parsed["valid"], (slot_id, parsed["errors"])
    assert parsed["has_info"]
    assert parsed["base_name"] == base
    assert parsed["canonical"] == info
    assert parsed["placing"]
    assert parsed["edit"]["preset"] == "natural"
    rule = parsed["rule"]
    if rule["none"]:
        assert rule["count"] is None and rule["people"] == []
    else:
        assert rule["count"]["min"] >= 1
        assert rule["count"]["max"] >= len(rule["people"])


def test_info_only_name_and_single_bar_name():
    only = parse_layer_info("placing: couple (wide) | rule: bride+groom(2) | edit: natural")
    assert only["has_info"] and only["valid"] and only["base_name"] == ""
    single = parse_layer_info("Rectangle 3 | placing: couple | rule: none | edit: b&w")
    assert single["base_name"] == "Rectangle 3"
    assert single["rule"]["none"] is True
    assert single["edit"]["preset"] == "b&w"


def test_case_and_space_tolerant():
    parsed = parse_layer_info("Rectangle 1||  PLACING :  Couple   (Wide) |Rule:Bride + Groom ( 2 )|EDIT: Warm")
    assert parsed["valid"], parsed["errors"]
    assert parsed["placing"] == "Couple (Wide)"
    assert parsed["rule"]["text"] == "bride+groom(2)"
    assert parsed["edit"]["preset"] == "warm tone"
    assert parsed["canonical"] == "placing: Couple (Wide) | rule: bride+groom(2) | edit: warm tone"


def test_rule_relations_objects_ranges_and_aliases():
    parsed = parse_layer_info("x || rule: Bride + fam:Bride  Uncle + obj:Marriage Building (3-5) | edit: black and white")
    assert parsed["valid"], parsed["errors"]
    rule = parsed["rule"]
    assert rule["people"] == [{"role": "bride", "relation": None}, {"role": "fam", "relation": "bride uncle"}]
    assert rule["objects"] == ["marriage building"]
    assert rule["count"] == {"min": 3, "max": 5}
    assert parsed["edit"]["preset"] == "b&w"
    friendly = parse_layer_info("x || rule: groom+friends(3+)")
    assert friendly["rule"]["text"] == "groom+frd(3+)"
    assert friendly["rule"]["count"] == {"min": 3, "max": None}


def test_event_categories_narrow_main_roles():
    assert "bday" in roles_for_event("birthday") and "bride" not in roles_for_event("birthday")
    assert "bride" in roles_for_event("wedding") and "bday" not in roles_for_event("wedding")
    assert parse_layer_info("x || rule: bday+fam(2-6)", event="birthday")["valid"]
    bad = parse_layer_info("x || rule: bday(1)", event="wedding")
    assert not bad["valid"] and "Unknown role 'bday'" in bad["errors"][0]["message"]
    extended = parse_layer_info("x || rule: groom+tm(2)", event="wedding", extra_roles=["tm"])
    assert extended["valid"]


@pytest.mark.parametrize(
    "name,field,fragment",
    [
        ("x || ", "info", "Nothing after ||"),
        ("x || placing couple", "info", "has no key"),
        ("x || mood: happy", "info", "Unknown key"),
        ("x || rule: a | rule: b", "rule", "written twice"),
        ("x || placing:  ", "placing", "Placing is empty"),
        ("x || rule: ", "rule", "Rule is empty"),
        ("x || rule: bride+groom(1)", "rule", "at most 1"),
        ("x || rule: frd(0)", "rule", "at least 1"),
        ("x || rule: frd(6-4)", "rule", "backwards"),
        ("x || rule: frd(many)", "rule", "not a number"),
        ("x || rule: none(2)", "rule", "none rule"),
        ("x || rule: bride+none", "rule", "none cannot"),
        ("x || rule: uncle(1)", "rule", "Unknown role"),
        ("x || rule: bride++groom(2)", "rule", "empty role"),
        ("x || rule: obj:", "rule", "obj needs a label"),
        ("x || rule: bride+bride(2)", "rule", "written twice"),
        ("x || rule: bride(2)(3)", "rule", "at the end"),
        ("x || edit: sepia", "edit", "Unknown edit"),
    ],
)
def test_malformed_names_give_field_errors(name, field, fragment):
    parsed = parse_layer_info(name, event="wedding")
    assert parsed["has_info"]
    assert not parsed["valid"]
    assert parsed["canonical"] is None
    assert any(err["field"] == field and fragment in err["message"] for err in parsed["errors"]), parsed["errors"]


@pytest.mark.parametrize("name", ["Rectangle 1", "Layer 5", "slot-reception-stage | scene:stage | roles:groom", "", "Frame 01"])
def test_names_without_info_stay_valid(name):
    parsed = parse_layer_info(name)
    assert parsed["has_info"] is False
    assert parsed["valid"] is True
    assert parsed["errors"] == []
    assert split_layer_name(name)[1] is None


def test_build_info_and_layer_name_round_trip():
    info = build_info({"placing": "couple (wide)", "rule": "bride+groom(2)", "edit": "natural"}, base_name="Layer 1")
    assert info["valid"]
    name = format_layer_name("Layer 1", info["canonical"])
    assert name == "Layer 1 || placing: couple (wide) | rule: bride+groom(2) | edit: natural"
    assert parse_layer_info(name)["canonical"] == info["canonical"]


# ---- PSD upload: slot layers carrying info ----

def make_slot_info_psd(path: Path, *, legacy_truncated: bool = True) -> Path:
    from PIL import Image
    from psd_tools import PSDImage
    from psd_tools.api.layers import PixelLayer
    from psd_tools.constants import Tag

    psd = PSDImage.new("RGB", (1200, 800))
    grey = (150, 150, 150)
    layers = [
        ("Background", (0, 0, 1200, 800), (235, 228, 218)),
        ("Rectangle 1 || placing: friends group (wide) | rule: frd(4-6) | edit: natural", (20, 20, 420, 360), grey),
        ("Layer 1 || placing: couple (full frame) | rule: bride+groom(2) | edit: warm tone", (440, 20, 780, 360), grey),
        ("placing: mandap (wide) | rule: none | edit: b&w", (800, 20, 1180, 360), grey),
        ("Rectangle 2 || placing: family | rule: fam:bride uncle+bride(3-5) | edit: natural", (20, 400, 420, 780), grey),
        ("Rectangle 3 || rule: uncle(9) | edit: sepia", (440, 400, 780, 780), grey),
        ("Rectangle 4", (800, 400, 1180, 780), grey),
        ("Layer 9 || placing: tiny badge | rule: none | edit: natural", (10, 10, 60, 40), grey),
    ]
    for name, (x1, y1, x2, y2), colour in layers:
        layer = PixelLayer.frompil(Image.new("RGB", (x2 - x1, y2 - y1), colour), psd, name, y1, x1)
        psd.append(layer)
    if legacy_truncated:
        # Photoshop's legacy Pascal name is short; the full name lives in the Unicode 'luni' block.
        target = psd[2]
        full = target.name
        target._record.name = full[:20]
        target._record.tagged_blocks.set_data(Tag.UNICODE_LAYER_NAME, full)
    psd.save(str(path))
    return path


def test_psd_upload_reads_layer_info_from_unicode_names(tmp_path):
    from app.blueprint import extract_psd_blueprint

    psd_path = make_slot_info_psd(tmp_path / "slot-info.psd")
    blueprint = extract_psd_blueprint(
        template_id="t-slot-info",
        event_type="wedding",
        orientation="landscape",
        sheet_size="12x8",
        style_type="classic",
        psd_path=psd_path,
        preview_path=tmp_path / "preview.png",
        blueprint_path=tmp_path / "blueprint.json",
        masks_dir=tmp_path / "masks",
    )
    by_name = {slot.slot_name: slot for slot in blueprint.slots}
    assert set(by_name) == {
        "slot-rectangle-1",
        "slot-layer-1",
        "slot-frame-03",
        "slot-rectangle-2",
        "slot-rectangle-3",
        "slot-rectangle-4",
    }
    friends = by_name["slot-rectangle-1"].layer_info
    assert friends["valid"] and friends["rule"]["text"] == "frd(4-6)" and friends["placing"] == "friends group (wide)"
    couple = by_name["slot-layer-1"].layer_info
    assert couple["base_name"] == "Layer 1" and couple["edit"]["preset"] == "warm tone"
    assert by_name["slot-frame-03"].layer_info["rule"]["none"] is True
    family = by_name["slot-rectangle-2"].layer_info
    assert family["rule"]["people"][0] == {"role": "fam", "relation": "bride uncle"}
    broken = by_name["slot-rectangle-3"].layer_info
    assert broken["valid"] is False and {e["field"] for e in broken["errors"]} == {"rule", "edit"}
    assert by_name["slot-rectangle-4"].layer_info is None
    saved = json.loads((tmp_path / "blueprint.json").read_text())
    assert any(slot.get("layer_info") for slot in saved["slots"])


def test_slot_layer_info_api_edit(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    # The service keeps its SQLite file and storage folder relative to the working directory.
    monkeypatch.chdir(tmp_path)
    (tmp_path / "storage").mkdir()
    import app.main as main

    psd_path = make_slot_info_psd(tmp_path / "slot-info.psd")
    with TestClient(main.app) as client:
        with psd_path.open("rb") as handle:
            response = client.post(
                "/api/v1/templates/upload",
                data={"event_type": "wedding", "orientation": "landscape", "sheet_size": "12x8", "style_type": "classic"},
                files={"template_file": ("slot-info.psd", handle, "image/vnd.adobe.photoshop")},
            )
        assert response.status_code == 200, response.text
        template_id = response.json()["id"]
        slots = client.get(f"/api/v1/templates/{template_id}/slots").json()
        friends = next(slot for slot in slots if slot["slot_name"] == "slot-rectangle-1")
        assert friends["layer_info"]["rule"]["text"] == "frd(4-6)"

        ok = client.patch(
            f"/api/v1/templates/{template_id}/slots/slot-rectangle-1/layer-info",
            json={"placing": "groom with friends (wide)", "rule": "groom+frd(3-5)", "edit": "warm"},
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["layer_info"]["canonical"] == "placing: groom with friends (wide) | rule: groom+frd(3-5) | edit: warm tone"
        again = client.get(f"/api/v1/templates/{template_id}/slots").json()
        friends = next(slot for slot in again if slot["slot_name"] == "slot-rectangle-1")
        assert friends["layer_info"]["source"] == "edited"
        assert friends["layer_info"]["base_name"] == "Rectangle 1"

        bad = client.patch(
            f"/api/v1/templates/{template_id}/slots/slot-rectangle-1/layer-info",
            json={"placing": "x", "rule": "bride+groom(1)", "edit": "natural"},
        )
        assert bad.status_code == 422
        assert bad.json()["detail"]["errors"][0]["field"] == "rule"
        missing = client.patch(f"/api/v1/templates/{template_id}/slots/nope/layer-info", json={"rule": "none"})
        assert missing.status_code == 404
