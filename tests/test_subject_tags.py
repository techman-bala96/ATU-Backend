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
