"""The built-in catalog is fifty designed spreads per cell, with slot rules on each."""
from app.template_library.premium_catalog import build_catalog_spread, gate_catalog
from app.template_library.print_spec import TEMPLATES_PER_CELL


def test_one_cell_has_fifty_distinct_indexes_and_a_fold_hero():
    spreads = [build_catalog_spread("wedding", "traditional", "landscape", "15x28", index) for index in range(1, TEMPLATES_PER_CELL + 1)]
    assert len(spreads) == 50
    assert any(any(slot.crosses_fold(spread.width, spread.height) for slot in spread.slots) for spread in spreads)
    signatures = {
        tuple((slot.x, slot.y, slot.w, slot.h) for slot in spread.slots) for spread in spreads
    }
    assert len(signatures) == 50
    hero = spreads[0].slots[0]
    assert hero.shot_type
    assert hero.required_roles or hero.subject_tags
    assert isinstance(hero.treatment, tuple)


def test_birthday_cake_spread_names_the_birthday_person():
    spread = build_catalog_spread("birthday", "traditional", "landscape", "15x28", 4)
    assert spread.chapter == "cake"
    assert spread.slots[0].shot_type == "cake_cutting"
    assert "birthday_person" in spread.slots[0].required_roles
    assert "cake" in spread.slots[0].subject_tags


def test_catalog_gate_builds_every_cell():
    counts = gate_catalog()
    assert counts["templates"] == 13 * 3 * 2 * 4 * 50
    assert counts["cells"] == 13 * 3 * 2 * 4
    assert counts["empty_spread"] == 0
    assert counts["missing_shot_type"] == 0
    assert counts["fold_hero_missing"] == 0
    assert counts["print_ready"] == 0
    assert counts["duplicate_geometry"] == 0
    assert counts["cross_event_worst_overlap"] < 0.2
