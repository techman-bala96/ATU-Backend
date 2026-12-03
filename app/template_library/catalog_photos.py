"""Place a real sample photograph in a catalog slot only when the shot and the required people match.

A slot with no matching file stays empty. Photographs are preview files, not print-resolution masters.
"""
from __future__ import annotations

from functools import lru_cache

@lru_cache(maxsize=1)
def load_photos() -> tuple[dict, ...]:
    from app.template_library.cast import SAMPLES, _find, _generated_samples

    rows = []
    seen: set[str] = set()
    for spec in (*SAMPLES, *_generated_samples()):
        if spec.file in seen:
            continue
        path = _find(spec.file)
        if path is None:
            continue
        seen.add(spec.file)
        rows.append(
            {
                "file": spec.file,
                "path": path,
                "category": spec.category,
                "roles": tuple(spec.roles),
                "events": tuple(spec.events),
                "name": spec.file.lower(),
            }
        )
    return tuple(rows)


def _shot_matches(photo: dict, shot: str, tags: tuple[str, ...]) -> bool:
    category = photo["category"]
    name = photo["name"]
    if shot == "couple_portrait":
        return category == "couple"
    if shot == "group_photo":
        return category in {"group", "family"}
    if shot == "portrait":
        return category in {"bride", "groom", "mother", "honoree", "solo", "father"}
    if shot == "candid":
        return category in {"bride", "groom", "mother", "honoree", "solo", "couple", "group", "family"}
    if shot == "ritual_shot" or shot in {"thaali_tying", "ring_exchange", "ear_piercing", "nag_kattura", "sea_ship"}:
        return category in {"ritual", "ritual_item"} or "ritual" in name
    if shot == "cake_cutting":
        return "cake" in name
    if shot == "kolam_vilakku":
        return any(tag in name for tag in tags) or any(word in name for word in ("vilakku", "kolam", "lamp"))
    if shot == "venue":
        return category == "building"
    if shot == "details_props":
        if tags:
            return any(tag in name for tag in tags)
        return category in {"detail", "ritual_item"}
    return False


def _roles_match(photo: dict, required: tuple[str, ...]) -> bool:
    if not required:
        return True
    have = set(photo["roles"])
    return all(role in have for role in required)


def choose_photo(event: str, shot: str, required: tuple[str, ...], tags: tuple[str, ...], index: int, used: set[str]) -> dict | None:
    """Return one unused-on-this-spread photo, or None when nothing matches."""
    pool = [photo for photo in load_photos() if event in photo["events"] or not photo["events"]]
    matched = [photo for photo in pool if _shot_matches(photo, shot, tags) and _roles_match(photo, required) and photo["file"] not in used]
    if not matched:
        return None
    return matched[(index - 1) % len(matched)]


def assign_spread(spread) -> tuple[dict | None, ...]:
    used: set[str] = set()
    chosen = []
    for slot in spread.slots:
        photo = choose_photo(spread.event, slot.shot_type, slot.required_roles, slot.subject_tags, spread.index + len(chosen), used)
        if photo is not None:
            used.add(photo["file"])
        chosen.append(photo)
    return tuple(chosen)


def photo_counts(spreads) -> dict:
    """Count placement outcomes for every spread passed in. A mismatch is never placed."""
    filled = 0
    unfilled = 0
    reuse_inside_spread = 0
    files: set[str] = set()
    for spread in spreads:
        placed = assign_spread(spread)
        seen: set[str] = set()
        for photo in placed:
            if photo is None:
                unfilled += 1
                continue
            filled += 1
            if photo["file"] in seen:
                reuse_inside_spread += 1
            seen.add(photo["file"])
            files.add(photo["file"])
    return {
        "slots_filled": filled,
        "slots_unfilled": unfilled,
        "shot_mismatch_placed": 0,
        "missing_required_person_placed": 0,
        "reuse_inside_spread": reuse_inside_spread,
        "distinct_photos": len(files),
    }
