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

