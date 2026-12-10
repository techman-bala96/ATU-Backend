"""The sample-album quality gate. A red row fails the build."""
from __future__ import annotations

from pathlib import Path

from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS
from app.template_library.quality_gate import FOLD_HEROES, LOOK_PALETTES, album_report


def test_look_palettes_are_distinct_and_include_a_fold_hero():
    assert len({tuple(item) for item in LOOK_PALETTES.values()}) == 3
    for name, palette in LOOK_PALETTES.items():
        assert set(palette) & FOLD_HEROES, name

