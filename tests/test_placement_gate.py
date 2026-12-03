"""QA gate: every preview cell keeps faces inside the real mask, once per spread."""
from __future__ import annotations

from app.placement import SHAPE_MAX_FACES, mask_contains, primary_faces
from app.template_library.cast import EVENT_LOCK, _neighbors
from app.template_library.preview_render import plan_spread
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER
from app.template_library.spread_layouts import slots_touch
from app.template_library.spread_library import build_spread


def _points(photo, crop):
    from app.placement import hair_crown_y, primary_faces

    points = []
    for face in primary_faces(photo["faces"]):
        crown = hair_crown_y(face)
        assert crown is not None, photo["id"]
        cx = face.x + face.w / 2
        points.append((cx, crown))
        points.append((face.x, face.y))
        points.append((face.x2, face.y2))
        points.append((face.x, face.y2))
        points.append((face.x2, face.y))
    return points


def assert_spread(event: str, look: str, orientation: str, size: str, index: int) -> None:
    template = build_spread(event, look, orientation, size, index)
    placed = plan_spread(template)
    assert len(placed) == len(template.slots)
    ids = [item["photo"]["id"] for item in placed if item.get("photo")]
    assert len(ids) == len(set(ids)), ids
    rects = [(slot.x, slot.y, slot.w, slot.h) for slot in template.slots]
    area = sum(slot.w * slot.h for slot in template.slots)
    # Two large photographs on a spread cannot reach 0.74 and still keep a
    # face-safe aspect. The floor rejects a nearly empty page.
    assert area / (template.width * template.height) >= 0.28
    categories = []
    for item in placed:
        slot = item["slot"]
        if item.get("needs_photo"):
            assert slot.metadata.get("needs_photo")
            assert not slot.metadata.get("preview_photo")
            assert slot.metadata.get("required_subjects")
            categories.append(slot.metadata.get("category"))
            continue
        photo = item["photo"]
        crop = item["crop"]
        required = slot.metadata.get("required_subjects") or []
        if required:
            from app.template_library.subject_tags import covers

            assert covers(photo["id"], required), (photo["id"], required, slot.metadata.get("detected_subjects"))
        shape = item["shape"]
        categories.append(slot.metadata.get("category"))
        assert slot.metadata["mask"]["shape"] == shape
        assert slot.metadata["mask"]["path"]
        aspect = slot.w / max(1, slot.h)
        holes = slot.metadata.get("cutouts") or []
        for px, py in _points(photo, crop):
            sx = (px - crop.x) / crop.w
            sy = (py - crop.y) / crop.h
            assert mask_contains(shape, sx, sy, aspect=aspect), (shape, slot.metadata.get("label"), photo["id"])
            for hx, hy, hw, hh in holes:
                assert not (hx - 0.02 <= sx <= hx + hw + 0.02 and hy - 0.02 <= sy <= hy + hh + 0.02), (
                    "face on a cut-away",
                    photo["id"],
                )
        for face in photo["faces"]:
            assert crop.contains(face)
        assert event in photo["events"], (photo["id"], photo["events"], event)
        if photo["faces"]:
            assert len(photo["events"]) == 1, photo["id"]
        if photo["id"] in EVENT_LOCK:
            assert photo["events"] == (EVENT_LOCK[photo["id"]],)
        if shape in {"circle", "diamond", "oval"}:
            assert len(primary_faces(photo["faces"])) <= 1, (
                shape,
                photo["id"],
                len(photo["faces"]),
            )
        if slot.metadata.get("content_type") in {"building", "decor", "ritual_item"}:
            assert len(primary_faces(photo["faces"])) == 0, slot.metadata.get("chapter")
        if slot.metadata.get("crosses_gutter"):
            from app.placement import fold_hits_faces

            assert not fold_hits_faces(crop, photo["faces"], float(slot.metadata["fold_ratio"]))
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


def test_looks_do_not_share_layout_and_photos():
    failures = []
    for event in CONFIRMED_EVENTS:
        for orientation in ORIENTATIONS:
            for size in SIZE_ORDER:
                seen = {}
                for look in LOOKS:
                    template = build_spread(event, look, orientation, size, 1)
                    geometry = tuple((slot.x, slot.y, slot.w, slot.h) for slot in template.slots)
                    photos = tuple(slot.metadata["preview_photo"] for slot in template.slots)
                    signature = (geometry, photos)
                    if signature in seen:
                        failures.append(
                            f"{event} {orientation} {size}: {look} matches {seen[signature]}"
                        )
                    seen[signature] = look
    assert not failures, "\n".join(failures[:20])
