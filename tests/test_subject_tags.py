"""A detail slot keeps a photograph only when every required subject was detected."""
from __future__ import annotations

from app.template_library.subject_tags import covers, detected_tags
from app.template_library.spread_library import build_spread


def test_flowers_without_a_lamp_cannot_fill_a_vilakku_slot():
    assert covers("fit-vilakku-flowers.jpg", ("vilakku", "flowers"))
    assert not covers("fit-wedding-thambalam-plate.jpg", ("vilakku", "flowers"))
    assert not covers("square-rice-bowl-detail.jpg", ("vilakku", "flowers"))
    assert "vilakku" not in detected_tags("fit-wedding-thambalam-plate.jpg")
    assert covers("fit-wedding-thambalam-plate.jpg", ("thambalam", "kumkum", "sandalwood"))


def test_object_slots_on_a_spread_match_or_stay_empty():
    spread = build_spread("wedding", "traditional", "landscape", "15x28", 1)
    object_slots = [
        slot for slot in spread.slots if slot.metadata.get("required_subjects")
    ]
    assert object_slots
    for slot in object_slots:
        required = slot.metadata["required_subjects"]
        if slot.metadata.get("needs_photo"):
            assert slot.metadata["preview_photo"] is None
            assert slot.metadata["needs_photo"] == required
            continue
        assert covers(slot.metadata["preview_photo"], required), (
            slot.metadata["preview_photo"],
            required,
            slot.metadata.get("detected_subjects"),
        )


def test_bangle_tray_is_kept_whole_and_not_upscaled():
    from app.placement import Crop
    from app.template_library.cast import _pool
    from app.template_library.object_fit import (
        box_inside,
        effective_dpi,
        fit_whole_object,
        margin_fraction,
        subject_box,
    )

    photo = next(item for item in _pool() if item["id"] == "gen-object-bangle-tray.jpg")
    placed = fit_whole_object(photo, (32, 32, 8336, 4436), 8400, 4500)
    assert placed is not None
    rect, crop = placed
    assert rect[2] <= photo["image"].width
    assert rect[3] <= photo["image"].height
    box = subject_box(photo["id"], photo["image"])
    assert box_inside(crop, box)
    assert margin_fraction(crop, box) >= 0.04
    assert effective_dpi(crop.w, crop.h, rect[2], rect[3]) >= 299
    assert isinstance(crop, Crop)
