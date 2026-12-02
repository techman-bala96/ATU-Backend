"""Rectangle / shape-frame → photo slot detection (no invented briefs)."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.blueprint import _clamp_bbox_to_canvas, _is_shape_frame_photo_candidate, _walk_slot_groups
from app.slot_instruction_parser import (
    is_shape_frame_layer_name,
    is_slot_layer_name,
    parse_shape_frame_slot,
)


def test_shape_frame_names_detected():
    assert is_shape_frame_layer_name("Rectangle 1")
    assert is_shape_frame_layer_name("Rectangle 1 copy 4")
    assert is_shape_frame_layer_name("Ellipse 2")
    assert is_shape_frame_layer_name("Rounded Rectangle 3")
    assert not is_shape_frame_layer_name("Background")
    assert not is_shape_frame_layer_name("Layer 1")
    assert not is_shape_frame_layer_name("Frame 01")  # industry alias, not shape-frame path
    assert not is_shape_frame_layer_name("slot-reception-stage")


def test_parse_shape_frame_does_not_invent_brief():
    slot_name, text, brief = parse_shape_frame_slot("Rectangle 1 copy 4")
    assert slot_name == "slot-rectangle-1-copy-4"
    assert text is None
    assert brief.needs_briefing is True
    assert brief.source == "shape_frame"
    assert brief.must_include_roles == []
    assert brief.scene_type is None
    assert brief.raw_layer_name == "Rectangle 1 copy 4"


def test_tiny_accent_bar_excluded():
    layer = SimpleNamespace(
        name="Rectangle 4 copy 6",
        kind="shape",
        bbox=(739, 1824, 947, 1881),  # 208×57
        left=739,
        top=1824,
        right=947,
        bottom=1881,
        width=208,
        height=57,
        has_vector_mask=lambda: True,
        has_mask=lambda: False,
        clipping=False,
        blend_mode="normal",
        vector_mask=None,
        transform=None,
        is_group=lambda: False,
        parent=None,
        clip_layers=[],
    )
    assert not _is_shape_frame_photo_candidate(layer, layer.name)


def test_large_rectangle_is_candidate():
    layer = SimpleNamespace(
        name="Rectangle 2",
        kind="shape",
        bbox=(-90, -207, 4200, 4707),
        left=-90,
        top=-207,
        right=4200,
        bottom=4707,
        width=4290,
        height=4914,
        has_vector_mask=lambda: True,
        has_mask=lambda: False,
        clipping=False,
        blend_mode="normal",
        vector_mask=None,
        transform=None,
        is_group=lambda: False,
        parent=None,
        clip_layers=[],
    )
    assert _is_shape_frame_photo_candidate(layer, layer.name)


def test_clamp_bleed_geometry():
    clamped = _clamp_bbox_to_canvas(-90, -207, 4290, 4914, 8400, 4500)
    assert clamped is not None
    x, y, w, h = clamped
    assert x == 0 and y == 0
    assert w == 4200
    assert h == 4500


def _layer(name: str, bbox: tuple[int, int, int, int], *, kind: str = "shape"):
    x1, y1, x2, y2 = bbox
    return SimpleNamespace(
        name=name,
        kind=kind,
        bbox=bbox,
        left=x1,
        top=y1,
        right=x2,
        bottom=y2,
        width=x2 - x1,
        height=y2 - y1,
        has_vector_mask=lambda: True,
        has_mask=lambda: False,
        clipping=False,
        blend_mode="normal",
        vector_mask=None,
        transform=None,
        is_group=lambda: False,
        parent=None,
        clip_layers=[],
    )


def test_walk_detects_rectangles_without_slot_prefix():
    # Mimic 1 (10).psd photo candidates (5 shapes ≥200px).
    layers = [
        _layer("Background", (0, 0, 8400, 4500), kind="pixel"),
        _layer("Rectangle 1", (6054, -450, 8532, 5682)),
        _layer("Rectangle 1 copy 4", (4390, 3101, 6629, 4213)),
        _layer("Rectangle 1 copy 5", (4390, 1989, 6629, 3101)),
        _layer("Rectangle 1 copy 6", (4390, 867, 6629, 1979)),
        _layer("Rectangle 2", (-90, -207, 4200, 4707)),
    ]
    # Background is not a shape-frame name → skipped.
    # Pixel Background with name Background: is_shape_frame false.
    psd = layers  # iterable of root layers

    slots = _walk_slot_groups(psd, canvas_size=(8400, 4500))
    assert len(slots) == 5
    assert all(s.instruction_text is None for s in slots)
    assert all((s.slot_brief or {}).get("needs_briefing") for s in slots)
    assert all(s.x >= 0 and s.y >= 0 for s in slots)
    assert all(s.x + s.w <= 8400 and s.y + s.h <= 4500 for s in slots)


def test_authored_slot_still_preferred_over_shape_heuristic():
    assert is_slot_layer_name("slot-wedding-stage")
    assert not is_shape_frame_layer_name("slot-wedding-stage")
