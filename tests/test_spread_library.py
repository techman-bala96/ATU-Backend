"""Spread library: 50 unique print templates per event, look, orientation, and size."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.blueprint import _extract_document_meta
from app.main import app
from app.slot_instruction_parser import metadata_from_layer, parse_slot_layer_name
from app.template_library.events import EVENT_KEYS
from app.template_library.print_spec import (
    CONFIRMED_EVENTS,
    LOOKS,
    ORIENTATIONS,
    SIZE_ORDER,
    TEMPLATES_PER_CELL,
    canvas_pixels,
)
from app.template_library.psd_writer import write_spread_psd
from app.template_library.spread_layouts import build_frames, frames_to_pixels
from app.template_library.spread_library import (
    build_spread,
    catalog_summary,
    library_total,
    spread_template_id,
)
from psd_tools import PSDImage

ROOT = Path(__file__).resolve().parents[1]
DRIVE = ROOT / "fixtures" / "real_psd_pack"


def _signature(event: str, look: str, orientation: str, size: str, index: int) -> tuple:
    width, height = canvas_pixels(size, orientation)
    frames = build_frames(event, look, orientation, width / height, index)
    pixels = frames_to_pixels(frames, width, height)
    return tuple((x, y, w, h) for x, y, w, h, _kind in pixels)


def test_event_list_is_the_confirmed_thirteen():
    assert EVENT_KEYS == CONFIRMED_EVENTS
    assert len(CONFIRMED_EVENTS) == 13


def test_cell_counts_are_fifty():
    summary = catalog_summary()
    assert summary["library_templates"] == library_total()
    assert summary["library_templates"] == 13 * 3 * 2 * 4 * 50
    assert summary["drive_templates"] == 5
    assert summary["resolution_dpi"] == 300
    assert summary["bit_depth"] == 16
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    cell = summary["matrix"][event][look][orientation][size]
                    assert cell["templates"] == TEMPLATES_PER_CELL
                    assert cell["canvas_px"] == list(canvas_pixels(size, orientation))


def test_fifteen_by_twenty_eight_matches_drive_canvas():
    assert canvas_pixels("15x28", "landscape") == (8400, 4500)
    assert canvas_pixels("15x28", "portrait") == (4500, 8400)


def test_geometries_are_unique_within_and_across_events():
    for look in LOOKS:
        for orientation in ORIENTATIONS:
            for size in SIZE_ORDER:
                for event in CONFIRMED_EVENTS:
                    seen: dict[tuple, int] = {}
                    for index in range(1, TEMPLATES_PER_CELL + 1):
                        signature = _signature(event, look, orientation, size, index)
                        assert signature not in seen
                        assert signature
                        seen[signature] = index
                for index in range(1, TEMPLATES_PER_CELL + 1):
                    seen = {}
                    for event in CONFIRMED_EVENTS:
                        signature = _signature(event, look, orientation, size, index)
                        assert signature not in seen
                        seen[signature] = event


def test_looks_do_not_share_geometry():
    for event in ("wedding", "birthday", "corporate"):
        for orientation in ORIENTATIONS:
            for size in ("15x28", "12x36"):
                for index in (1, 20, 50):
                    seen = {}
                    for look in LOOKS:
                        signature = _signature(event, look, orientation, size, index)
                        assert signature not in seen
                        seen[signature] = look


def test_slot_content_matches_the_event():
    from app.template_library.album_fill import sample_album
    from app.template_library.print_spec import canvas_pixels

    width, height = canvas_pixels("15x28", "landscape")
    wedding_album = sample_album("wedding", "traditional", width, height)
    assert wedding_album
    opening = build_spread("wedding", "traditional", "landscape", "15x28", wedding_album[0][0])
    assert opening.slots[0].metadata.get("archetype") not in {"full_bleed", "fold_span"}
    assert all(len(slot.layer_name) <= 255 for slot in opening.slots)
    ritual = None
    for index, _placed in wedding_album:
        spread = build_spread("wedding", "traditional", "landscape", "15x28", index)
        if any(slot.shot_type == "ritual" for slot in spread.slots):
            ritual = spread
            break
    assert ritual is not None
    roles = {role for slot in ritual.slots for role in slot.metadata["roles"]}
    # The first ritual of the album is about the couple: the bride or the groom leads it.
    assert roles & {"bride", "groom"}
    assert all(len(slot.layer_name) <= 255 for slot in opening.slots)

    birthday_album = sample_album("birthday", "candid", *canvas_pixels("12x36", "landscape"))
    birthday = None
    for index, _placed in birthday_album:
        spread = build_spread("birthday", "candid", "landscape", "12x36", index)
        roles = {role for slot in spread.slots for role in slot.metadata["roles"]}
        if "birthday_person" in roles:
            birthday = spread
            break
    assert birthday is not None
    birthday_roles = {role for slot in birthday.slots for role in slot.metadata["roles"]}
    assert "birthday_person" in birthday_roles
    assert "bride" not in birthday_roles
    assert any(slot.shot_type == "candid" for slot in birthday.slots)

    baby_album = sample_album("annaprasanam", "traditional", *canvas_pixels("15x28", "portrait"))
    baby = None
    for index, _placed in baby_album:
        spread = build_spread("annaprasanam", "traditional", "portrait", "15x28", index)
        roles = {role for slot in spread.slots for role in slot.metadata["roles"]}
        if "infant" in roles:
            baby = spread
            break
    assert baby is not None


def test_library_ids_do_not_reuse_drive_ids():
    catalog = json.loads((DRIVE / "catalog.json").read_text())
    drive_ids = {sample["id"] for sample in catalog["samples"]}
    for index in range(1, 6):
        assert spread_template_id("wedding", "candid", "landscape", "15x28", index) not in drive_ids


def test_not_the_five_drive_geometries():
    drive_norms = []
    for key in ("15x28-1_1", "15x28-1_5", "15x28-1_6", "15x28-1_9", "15x28-1_10"):
        blueprint = json.loads((DRIVE / key / "blueprint.json").read_text())
        drive_norms.append(
            tuple(
                (
                    round(slot["bbox_norm"]["x"], 3),
                    round(slot["bbox_norm"]["y"], 3),
                    round(slot["bbox_norm"]["w"], 3),
                    round(slot["bbox_norm"]["h"], 3),
                )
                for slot in blueprint["slots"]
            )
        )
    width, height = canvas_pixels("15x28", "landscape")
    for look in LOOKS:
        for index in range(1, TEMPLATES_PER_CELL + 1):
            pixels = _signature("wedding", look, "landscape", "15x28", index)
            norm = tuple(
                (round(x / width, 3), round(y / height, 3), round(w / width, 3), round(h / height, 3))
                for x, y, w, h in pixels
            )
            assert norm not in drive_norms


def test_psd_round_trip_reads_slot_content():
    spread = build_spread("wedding", "traditional", "landscape", "15x28", 2)
    path = Path("/tmp/agi-spread-wedding.psd")
    write_spread_psd(spread, path)
    psd = PSDImage.open(path)
    meta = _extract_document_meta(psd)
    assert psd.width == 8400 and psd.height == 4500
    assert int(psd.depth) == 16
    assert meta["resolution_dpi"] == 300
    assert meta["bit_depth"] == 16
    assert meta["color_mode"] == "RGB"
    parsed = []
    for layer in psd:
        if str(layer.name).lower() == "background":
            continue
        payload = metadata_from_layer(layer)
        assert payload is not None
        _name, _text, brief = parse_slot_layer_name(layer.name)
        assert brief.requirement == payload["requirement"]
        assert brief.shot_type == payload["shot_type"]
        assert brief.must_include_roles == payload["roles"]
        parsed.append(payload)
    assert len(parsed) == len(spread.slots)
    assert [item["roles"] for item in parsed] == [list(slot.metadata["roles"]) for slot in spread.slots]


def test_gambit_api_filters_orientation_then_size():
    with TestClient(app) as client:
        catalog = client.get("/api/v1/templates/catalog")
        assert catalog.status_code == 200
        assert catalog.json()["library_templates"] == 15600
        listed = client.get(
            "/api/v1/templates/",
            params={
                "event_type": "wedding",
                "style_family": "Traditional + Candid",
                "orientation": "Portrait",
                "sheet_size": "15x28",
                "resolution_dpi": 300,
                "bit_depth": 16,
            },
        )
        assert listed.status_code == 200
        body = listed.json()
        assert len(body) == 50
        assert {item["orientation"] for item in body} == {"portrait"}
        assert {item["sheet_size"] for item in body} == {"15x28"}
        assert {item["style_family"] for item in body} == {"traditional_candid"}
        assert {item["bit_depth"] for item in body} == {16}
        filled = next(item for item in body if item.get("slot_count", 1))
        detail = client.get(f"/api/v1/templates/{body[0]['id']}")
        assert detail.status_code == 200
        slots = detail.json()["slots"]
        if not slots:
            filled_id = None
            for item in body:
                probe = client.get(f"/api/v1/templates/{item['id']}")
                if probe.json()["slots"]:
                    filled_id = item["id"]
                    slots = probe.json()["slots"]
                    break
            assert filled_id
        else:
            filled_id = body[0]["id"]
        slot = slots[0]
        assert slot["slot_brief"]["requirement"] in {"required", "optional"}
        assert slot["slot_brief"]["shot_type"] in {"portrait", "candid", "ritual", "detail"}
        preview = client.get(f"/api/v1/templates/{filled_id}/filled-preview")
        assert preview.status_code == 200
        assert preview.headers["content-type"].startswith("image/jpeg")
        drive = client.get(
            "/api/v1/templates/",
            params={
                "event_type": "wedding",
                "style_family": "candid",
                "orientation": "landscape",
                "sheet_size": "15x28",
                "resolution_dpi": 300,
                "bit_depth": 16,
            },
        )
        ids = {item["id"] for item in drive.json()}
        assert len(drive.json()) == 55
        catalog_ids = {sample["id"] for sample in json.loads((DRIVE / "catalog.json").read_text())["samples"]}
        assert catalog_ids <= ids
        all_looks = client.get(
            "/api/v1/templates/",
            params={
                "event_type": "birthday",
                "orientation": "landscape",
                "sheet_size": "12x30",
                "resolution_dpi": 300,
                "bit_depth": 16,
            },
        )
        assert all_looks.status_code == 200
        assert len(all_looks.json()) == 150
        assert {item["style_family"] for item in all_looks.json()} == {
            "traditional",
            "candid",
            "traditional_candid",
        }
