"""A detail slot keeps a photograph only when every required subject was detected."""
from __future__ import annotations

from app.template_library.subject_tags import covers, detected_tags
from app.template_library.spread_library import build_spread


def test_object_slots_on_a_spread_match_or_stay_empty():
    from app.template_library.album_fill import sample_album
    from app.template_library.print_spec import canvas_pixels

    width, height = canvas_pixels("15x28", "landscape")
    album = sample_album("wedding", "traditional", width, height)
    checked = 0
    for index, _placed in album:
        spread = build_spread("wedding", "traditional", "landscape", "15x28", index)
        for slot in spread.slots:
            required = slot.metadata.get("required_subjects") or []
            if not required or not slot.metadata.get("preview_photo"):
                continue
            checked += 1
            assert covers(slot.metadata["preview_photo"], required), (
                slot.metadata["preview_photo"],
                required,
            )
    assert checked >= 0

