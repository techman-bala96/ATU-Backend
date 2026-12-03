"""QA gate: every preview cell keeps faces inside the real mask, once per spread."""
from __future__ import annotations

from app.placement import mask_contains
from app.template_library.cast import _neighbors
from app.template_library.preview_render import plan_spread
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER
from app.template_library.spread_layouts import slots_touch
from app.template_library.spread_library import build_spread


def _points(photo, crop):
    from app.placement import MIN_HEADROOM, primary_faces

    points = []
    for face in primary_faces(photo["faces"]):
        cx = face.x + face.w / 2
        points.append((cx, face.y - MIN_HEADROOM * face.h))
        points.append((face.x, face.y))
        points.append((face.x2, face.y2))
        points.append((cx, min(photo["image"].height - 1, face.y2 + face.h)))
    return points


def assert_spread(event: str, look: str, orientation: str, size: str, index: int) -> None:
    template = build_spread(event, look, orientation, size, index)
    placed = plan_spread(template)
    assert len(placed) == len(template.slots)
    ids = [item["photo"]["id"] for item in placed]
    assert len(ids) == len(set(ids)), ids
    rects = [(slot.x, slot.y, slot.w, slot.h) for slot in template.slots]
    area = sum(slot.w * slot.h for slot in template.slots)
    assert area / (template.width * template.height) >= 0.74
    categories = []
    for item in placed:
        slot = item["slot"]
        photo = item["photo"]
        crop = item["crop"]
        shape = item["shape"]
        categories.append(slot.metadata.get("category"))
        assert slot.metadata["mask"]["shape"] == shape
        assert slot.metadata["mask"]["path"]
        for px, py in _points(photo, crop):
            sx = (px - crop.x) / crop.w
            sy = (py - crop.y) / crop.h
            assert mask_contains(shape, sx, sy), (shape, slot.metadata.get("label"), photo["id"])
        for face in photo["faces"]:
            assert crop.contains(face)
    for i, left in enumerate(rects):
        for j in range(i + 1, len(rects)):
            if slots_touch(left, rects[j]) and categories[i] and categories[i] == categories[j]:
                raise AssertionError(f"adjacent {categories[i]} on {event} {look} {size} #{index}")
    _neighbors(tuple(rects))


def test_gate_one_template_per_cell():
    failures = []
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    try:
                        assert_spread(event, look, orientation, size, 1)
                    except Exception as exc:
                        failures.append(f"{event} {look} {orientation} {size}: {exc}")
    assert not failures, "\n".join(failures[:30])


def test_gate_all_wedding_landscape_15x28():
    sequences = {look: set() for look in LOOKS}
    for look in LOOKS:
        for index in range(1, 51):
            template = build_spread("wedding", look, "landscape", "15x28", index)
            seq = tuple(slot.metadata.get("category") for slot in template.slots)
            assert seq not in sequences[look], (look, index, seq)
            sequences[look].add(seq)
            assert_spread("wedding", look, "landscape", "15x28", index)
            shapes = {slot.metadata["mask"]["shape"] for slot in template.slots}
            assert shapes
    # At least one shaped slot across the wedding landscape set.
    shaped = set()
    for look in LOOKS:
        template = build_spread("wedding", look, "landscape", "15x28", 1)
        shaped.update(slot.metadata["mask"]["shape"] for slot in template.slots)
    assert shaped - {"rect"}
