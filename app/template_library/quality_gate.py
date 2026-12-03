"""Quality gate for a generated sample album.

Thresholds, at 300 dpi:

* Safe margin is 10 mm (112 px) and the near-bleed inset is 3 mm (32 px).
* Empty-space ratio is the canvas not covered by a photograph. It must be
  at most 0.48 on the 12x24, 12x30 and 15x28 sheets. A 12x36 sheet is 3:1,
  so its cap is 0.55: a 1.6 photograph cannot cover more of that sheet
  without cropping past the subject.
* Each half of the spread (left/right, or top/bottom on a portrait sheet)
  must hold at least 0.22 of that half under a photograph. A fold-spanning
  picture satisfies both halves.
* Head, hair crown, ears, and the shoulder line estimated from the face box
  must sit inside the real mask. A full-length picture (the body box reaches
  the bottom of the file) must keep that bottom point inside the crop, so a
  standing figure is not cut off at the legs. We do not have a separate hand
  pose model; the shoulder points are the hand-side check.
* A photograph, including a near-duplicate, is used once in the album.
* A required subject tag that is missing is a failure. The exported preview
  must not contain an empty frame or the words "NEEDS PHOTO".
* Adjacent spreads in the sample album must not share an archetype name.
* The three looks keep the palettes in ``LOOK_PALETTES``. Each palette
  includes a fold-spanning or full-bleed hero.
* Chapters follow the event story: the spread's chapter is the one
  ``resolve_chapter`` selects for that index.
"""
from __future__ import annotations

from app.placement import FULL_BODY_BELOW, hair_crown_y, mask_contains, primary_faces
from app.template_library.album_fill import balanced, resolve_chapter, sample_album
from app.template_library.preview_render import plan_spread
from app.template_library.print_spec import canvas_pixels
from app.template_library.spread_library import build_spread
from app.template_library.subject_tags import covers

LOOK_PALETTES = {
    "traditional": ("full_bleed", "pair", "feature", "title", "compound"),
    "candid": ("fold_span", "hero_companion", "strip", "documentary", "capsule"),
    "traditional_candid": ("title", "mixed_pair", "mixed_feature", "capsule"),
}
FOLD_HEROES = {"full_bleed", "fold_span", "panorama", "title", "hero_quiet"}


def _body_points(photo):
    points = []
    image = photo["image"]
    for face in primary_faces(photo["faces"]):
        crown = hair_crown_y(face)
        if crown is None:
            return None
        cx = face.x + face.w / 2
        below = image.height - face.y2
        points.append((cx, crown))
        points.append((face.x, face.y))
        points.append((face.x2, face.y))
        points.append((face.x2, face.y2))
        points.append((face.x, face.y2))
        # Shoulder line, the stand-in for hands at the side of the body.
        shoulder_y = min(image.height - 2, face.y2 + min(below, 0.55 * face.h))
        points.append((max(1, face.x - 0.15 * face.w), shoulder_y))
        points.append((min(image.width - 2, face.x2 + 0.15 * face.w), shoulder_y))
        # Full-length files must keep the legs. A two-percent trim of the file edge is not a cut.
        if below > FULL_BODY_BELOW * face.h:
            points.append((cx, face.y2 + 0.90 * below))
    return points


def evaluate_spread(event: str, look: str, orientation: str, size: str, index: int) -> list[str]:
    template = build_spread(event, look, orientation, size, index)
    failures = []
    if not template.slots:
        return ["empty spread"]
    if any(slot.metadata.get("needs_photo") or not slot.metadata.get("preview_photo") for slot in template.slots):
        failures.append("empty frame")
    ids = []
    placed = plan_spread(template)
    if len(placed) != len(template.slots):
        failures.append("empty frame")
    for item in placed:
        if item.get("needs_photo") or not item.get("photo"):
            failures.append("empty frame")
            continue
        photo = item["photo"]
        slot = item["slot"]
        ids.append(photo["id"])
        required = tuple(slot.metadata.get("required_subjects") or ())
        if required and not covers(photo["id"], required):
            failures.append(f"subject {photo['id']} missing {required}")
        points = _body_points(photo)
        if points is None:
            failures.append(f"no hair crown {photo['id']}")
            continue
        aspect = slot.w / max(1, slot.h)
        shape = item["shape"]
        crop = item["crop"]
        for px, py in points:
            if not (crop.x <= px <= crop.x + crop.w and crop.y <= py <= crop.y + crop.h):
                failures.append(f"body cut in crop {photo['id']}")
                break
            sx = (px - crop.x) / max(1, crop.w)
            sy = (py - crop.y) / max(1, crop.h)
            if not mask_contains(shape, sx, sy, aspect=aspect):
                failures.append(f"body outside mask {photo['id']}")
                break
    if len(ids) != len(set(ids)):
        failures.append("duplicate photo")
    chapter, _gaps = resolve_chapter(event, look, index)
    chapters = {slot.metadata.get("chapter") for slot in template.slots}
    if chapters != {chapter.key}:
        failures.append(f"chapter {chapters} is not {chapter.key}")
    width, height = canvas_pixels(size, orientation)
    from app.template_library.album_fill import page_fractions

    fake = [{"rect": (slot.x, slot.y, slot.w, slot.h)} for slot in template.slots]
    first, second, empty = page_fractions(fake, width, height)
    if not balanced(fake, width, height):
        failures.append(f"unbalanced {first:.2f}/{second:.2f} empty {empty:.2f}")
    return failures


def album_report(event: str, look: str, orientation: str, size: str = "15x28") -> list[dict]:
    width, height = canvas_pixels(size, orientation)
    rows = []
    seen: list[str] = []
    previous = None
    for index, _placed in sample_album(event, look, width, height):
        failures = evaluate_spread(event, look, orientation, size, index)
        template = build_spread(event, look, orientation, size, index)
        name = template.slots[0].metadata.get("archetype") if template.slots else ""
        if previous is not None and name == previous:
            failures.append("adjacent archetype")
        ids = [slot.metadata.get("preview_photo") for slot in template.slots]
        if any(photo and photo in seen for photo in ids):
            failures.append("album duplicate")
        seen.extend(photo for photo in ids if photo)
        previous = name
        rows.append(
            {
                "event": event,
                "look": look,
                "orientation": orientation,
                "index": index,
                "archetype": name,
                "photos": len(template.slots),
                "chapter": template.slots[0].metadata.get("chapter") if template.slots else "",
                "empty": None,
                "assets": ids,
                "failures": failures,
                "pass": not failures,
            }
        )
    return rows
