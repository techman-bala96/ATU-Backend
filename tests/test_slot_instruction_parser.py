"""Unit tests for PSD slot layer → instruction / slot_brief parsing."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.slot_instruction_parser import (
    compose_instruction_text,
    is_slot_layer_name,
    normalize_slot_name,
    parse_slot_layer_name,
)


def test_is_slot_layer_name_accepts_atu_and_industry():
    assert is_slot_layer_name("slot-reception-front-entrance")
    assert is_slot_layer_name("slot-01")
    assert is_slot_layer_name("Frame 01")
    assert is_slot_layer_name("Photo 12")
    assert is_slot_layer_name("PBDTPL-3")
    assert not is_slot_layer_name("Background")
    assert not is_slot_layer_name("instr-wide-shot")


def test_parse_underscore_tags_reception_entrance():
    name = (
        "slot-reception-front-entrance__scene=entrance__roles=host+hostess+groom+bride"
        "__faces=2-4__pose=full_body__exclude=photographer__objects=decor+entrance"
    )
    slot_name, text, brief = parse_slot_layer_name(name)
    assert slot_name == "slot-reception-front-entrance"
    assert brief.scene_type == "entrance"
    assert brief.chapter == "reception"
    assert brief.must_include_roles == ["host", "hostess", "groom", "bride"]
    assert brief.must_exclude_roles == ["photographer"]
    assert brief.min_faces == 2
    assert brief.max_faces == 4
    assert brief.pose_type == "full_body"
    assert brief.required_objects == ["decor", "entrance"]
    assert "include host" in text.lower()
    assert "entrance" in text.lower()


def test_parse_pipe_form_with_free_text():
    name = (
        "slot-muhurtham-thaali | scene:thaali | roles:groom,bride | faces:2 | "
        "Close-up of thaali tying with couple"
    )
    slot_name, text, brief = parse_slot_layer_name(name)
    assert slot_name == "slot-muhurtham-thaali"
    assert brief.scene_type == "thaali"
    assert brief.chapter == "muhurtham"
    assert brief.must_include_roles == ["groom", "bride"]
    assert brief.min_faces == 2
    assert brief.max_faces == 2
    assert "thaali tying" in text.lower()


def test_parse_family_group_vs_entrance():
    _, _, entrance = parse_slot_layer_name(
        "slot-reception-front-entrance__scene=reception_entrance__roles=couple"
    )
    _, _, family = parse_slot_layer_name(
        "slot-reception-group-family__scene=family_group__roles=family__faces=5+"
    )
    assert entrance.scene_type in {"entrance", "reception_entrance"}
    assert family.scene_type == "family_group"
    assert family.min_faces == 5
    assert family.max_faces is None


def test_industry_frame_normalized():
    slot_name, text, brief = parse_slot_layer_name("Frame 01")
    assert slot_name == "slot-frame-01"
    assert brief.raw_layer_name == "Frame 01"
    assert text  # humanized fallback


def test_parent_group_sets_chapter():
    _, _, brief = parse_slot_layer_name(
        "slot-stage-hero__roles=birthday_person+mother+father",
        parent_group_name="Birthday",
    )
    assert brief.chapter == "birthday"
    assert brief.must_include_roles == ["birthday_person", "mother", "father"]


def test_compose_instruction_from_slug_only():
    _, text, brief = parse_slot_layer_name("slot-engagement-ring-exchange")
    assert brief.chapter == "engagement"
    assert "ring" in (brief.scene_type or "")
    assert "Engagement" in text


def test_normalize_slot_name_strips_tags():
    assert (
        normalize_slot_name("slot-cake__roles=couple__faces=2")
        == "slot-cake"
    )


def test_extra_free_text_from_instruction_child():
    _, text, brief = parse_slot_layer_name(
        "slot-corporate-award",
        extra_free_text="CEO presenting award on stage",
    )
    assert brief.free_text and "CEO presenting" in brief.free_text
    assert "CEO presenting" in text


def test_shot_optional_roles_and_treatment_are_separate_fields():
    _name, _text, brief = parse_slot_layer_name(
        "slot-birthday-cake__shot=cake_cutting__roles=birthday_person__optional=mother+father__objects=cake__treatment=warm"
    )
    assert brief.shot_type == "cake_cutting"
    assert brief.must_include_roles == ["birthday_person"]
    assert brief.optional_roles == ["mother", "father"]
    assert brief.required_objects == ["cake"]
    assert brief.treatment == ["warm"]
