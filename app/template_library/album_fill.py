"""One chapter per spread, then a hard reject and a score.

A photograph is refused when it was already used on this spread, when it is a
near-duplicate of another frame, when a required subject is missing, when the
mask would cut a face or drop someone from a group, or when a face sits on the
fold. Venue and mandap stills are not repeated on the next spread.

If the chapter has no usable photograph, the spread moves to the next chapter
that can be filled and the gap is recorded in metadata. Nothing is printed on
the page in place of the missing subject.
"""
from __future__ import annotations

from app.placement import visually_same
from app.template_library.archetypes import SAFE, archetype_at
from app.template_library.cast import _fit_shape, _look_allows, _pool
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS
from app.template_library.spread_layouts import _layout_code, layout_rect, layout_shapes
from app.template_library.stories import STORIES
from app.template_library.subject_tags import covers, detected_tags

_CATS = {
    "person": {"bride", "groom", "solo", "mother", "honoree", "leader", "baby", "priest", "guest"},
    "couple": {"couple", "pair"},
    "group": {"family", "group"},
    "ritual": {"ritual", "couple", "priest"},
    "building": {"building"},
    "decor": {"detail", "building", "ritual_item"},
    "ritual_item": {"ritual_item", "detail"},
}
_VENUE = {"building", "mandap"}
_PALETTE = {
    "traditional": ("full_bleed", "pair", "feature", "title", "compound"),
    "candid": ("fold_span", "hero_companion", "strip", "documentary", "capsule"),
    "traditional_candid": ("title", "mixed_pair", "mixed_feature", "capsule"),
}


def _candidates(event: str, look: str, chapter):
    photos = [photo for photo in _pool() if event in photo["events"] and _look_allows(photo["id"], look)]
    if chapter.subjects:
        return [photo for photo in photos if not photo["faces"] and covers(photo["id"], chapter.subjects)]
    cats = _CATS.get(chapter.content_type, set())
    return [photo for photo in photos if photo["spec"].category in cats]


def resolve_chapter(event: str, look: str, index: int):
    """The story chapter for this spread, or the next one the pool can fill."""
    story = STORIES[event]
    start = (index - 1) % len(story)
    gaps = []
    for offset in range(len(story)):
        chapter = story[(start + offset) % len(story)]
        if _candidates(event, look, chapter):
            return chapter, tuple(gaps)
        if chapter.subjects:
            gaps.append(
                {
                    "chapter": chapter.key,
                    "label": chapter.label,
                    "required_subjects": list(chapter.subjects),
                }
            )
    return story[start], tuple(gaps)


def _score(photo, rect, role: str, chapter) -> float:
    _x, _y, w, h = rect
    aspect = w / max(1, h)
    image_aspect = photo["image"].width / max(1, photo["image"].height)
    score = 1.0 - min(1.0, abs(image_aspect - aspect) / 2)
    if role in {"hero", "panorama", "cover"}:
        score += 0.4 + min(0.3, len(photo["faces"]) * 0.05)
    if chapter.subjects and covers(photo["id"], chapter.subjects):
        score += 0.5
    if photo["faces"]:
        score += 0.1
    return score


def _role(rect, rects, index: int, crosses: bool) -> str:
    area = rect[2] * rect[3]
    largest = max(item[2] * item[3] for item in rects)
    if area == largest:
        if index == 1 and len(rects) == 1:
            return "cover"
        return "panorama" if crosses else "hero"
    if area < largest * 0.45:
        return "detail"
    return "group"


def fill_spread(event: str, look: str, width: int, height: int, index: int, blocked: set[str] | None = None):
    chapter, gaps = resolve_chapter(event, look, index)
    code = _layout_code(event, look, index)
    rects = layout_rect(width, height, code)
    shapes = layout_shapes(width, height, code)
    name = archetype_at(width, height, code)
    blocked = blocked or set()
    chosen = []
    hashes = []
    pool = _candidates(event, look, chapter)
    for slot, rect in enumerate(rects):
        shape = shapes[slot] if slot < len(shapes) else "rect"
        fold = None
        if width > height and rect[0] < width / 2 < rect[0] + rect[2]:
            fold = (width / 2 - rect[0]) / rect[2]
        crosses = fold is not None
        role = _role(rect, rects, index, crosses)
        best = None
        best_score = -1.0
        best_shape = shape
        for photo in pool:
            if photo["id"] in {item["id"] for item in chosen} or photo["id"] in blocked:
                continue
            if any(visually_same(photo["hash"], prev) for prev in hashes):
                continue
            if chapter.subjects and not covers(photo["id"], chapter.subjects):
                continue
            fitted = _fit_shape(photo, rect, slot, fold, None, shape if shape != "rect" else None)
            if fitted is None:
                continue
            value = _score(photo, rect, role, chapter)
            if role in {"hero", "panorama", "cover"}:
                value += 0.2
            if value > best_score:
                best = photo
                best_score = value
                best_shape = fitted[0]
        if best is None:
            continue
        chosen.append(
            {
                **best,
                "shape": best_shape,
                "rect": rect,
                "role": role,
                "archetype": name,
                "chapter_key": chapter.key,
                "chapter_label": chapter.label,
                "fill_score": round(best_score, 3),
                "subject_gaps": gaps,
                "required_subjects": chapter.subjects,
            }
        )
        hashes.append(best["hash"])
    if not chosen and pool:
        for photo in pool:
            if photo["id"] in blocked or any(visually_same(photo["hash"], prev) for prev in hashes):
                continue
            rect = max(rects, key=lambda item: item[2] * item[3])
            fold = None
            if width > height and rect[0] < width / 2 < rect[0] + rect[2]:
                fold = (width / 2 - rect[0]) / rect[2]
            fitted = _fit_shape(photo, rect, 0, fold, None, None)
            if fitted is None:
                continue
            chosen.append(
                {
                    **photo,
                    "shape": fitted[0],
                    "rect": rect,
                    "role": "hero",
                    "archetype": "fold_span",
                    "chapter_key": chapter.key,
                    "chapter_label": chapter.label,
                    "fill_score": 0.5,
                    "subject_gaps": gaps,
                    "required_subjects": chapter.subjects,
                }
            )
            break
    return tuple(chosen)


def page_fractions(placed, width: int, height: int) -> tuple[float, float, float]:
    """Left/right (or top/bottom) photo coverage, and the empty-space ratio.

    A spread passes when each half holds at least 0.22 of its area, or one
    fold-crossing photograph puts at least 0.18 of each half under the picture,
    and the ivory outside the photographs is at most 0.48 of the canvas.
    That 0.48 cap is the even mat around a composed block, not an empty page.
    """
    if not placed or width < 1 or height < 1:
        return 0.0, 0.0, 1.0
    if width >= height:
        mid = width / 2
        page = mid * height
        first = second = 0.0
        for item in placed:
            x, _y, w, h = item["rect"]
            first += max(0.0, min(x + w, mid) - max(x, 0.0)) * h
            second += max(0.0, min(x + w, width) - max(x, mid)) * h
    else:
        mid = height / 2
        page = width * mid
        first = second = 0.0
        for item in placed:
            _x, y, w, h = item["rect"]
            first += max(0.0, min(y + h, mid) - max(y, 0.0)) * w
            second += max(0.0, min(y + h, height) - max(y, mid)) * w
    total = sum(item["rect"][2] * item["rect"][3] for item in placed)
    empty = 1.0 - total / float(width * height)
    return first / page, second / page, empty


def balanced(placed, width: int, height: int) -> bool:
    first, second, empty = page_fractions(placed, width, height)
    # A 3:1 sheet cannot hold a 1.6 photograph without a wider mat.
    # 0.48 is the cap on the 12x24 through 15x28 sheets. 0.55 is the cap on 12x36.
    limit = 0.55 if max(width, height) / max(1, min(width, height)) > 2.6 else 0.48
    if empty > limit:
        return False
    return first >= 0.22 and second >= 0.22


def _place_on(chapter, pool, rects, shapes, width, height, blocked, name, gaps):
    chosen = []
    hashes = []
    for slot, rect in enumerate(rects):
        shape = shapes[slot] if slot < len(shapes) else "rect"
        fold = None
        if width > height and rect[0] < width / 2 < rect[0] + rect[2]:
            fold = (width / 2 - rect[0]) / rect[2]
        crosses = fold is not None
        role = _role(rect, rects, 1, crosses)
        best = None
        best_score = -1.0
        best_shape = shape
        for photo in pool:
            if photo["id"] in {item["id"] for item in chosen} or photo["id"] in blocked:
                continue
            if any(visually_same(photo["hash"], prev) for prev in hashes):
                continue
            if chapter.subjects and not covers(photo["id"], chapter.subjects):
                continue
            fitted = _fit_shape(photo, rect, slot, fold, None, shape if shape != "rect" else None)
            if fitted is None:
                continue
            value = _score(photo, rect, role, chapter)
            if value > best_score:
                best = photo
                best_score = value
                best_shape = fitted[0]
        if best is None:
            return tuple()
        chosen.append(
            {
                **best,
                "shape": best_shape,
                "rect": rect,
                "role": role,
                "archetype": name,
                "chapter_key": chapter.key,
                "chapter_label": chapter.label,
                "fill_score": round(best_score, 3),
                "subject_gaps": gaps,
                "required_subjects": chapter.subjects,
            }
        )
        hashes.append(best["hash"])
    return tuple(chosen)


def iter_album(event: str, look: str, width: int, height: int):
    """Walk the story. Try every skeleton in this look before skipping a chapter."""
    from app.template_library.archetypes import layout_sheet
    from app.template_library.print_spec import CONFIRMED_EVENTS

    used: set[str] = set()
    previous = None
    event_i = CONFIRMED_EVENTS.index(event)
    for index in range(1, 51):
        chapter, gaps = resolve_chapter(event, look, index)
        pool = _candidates(event, look, chapter)
        placed = tuple()
        if pool:
            order = [kind for kind in _PALETTE.get(look, ()) if kind != previous]
            order += [kind for kind in _PALETTE.get(look, ()) if kind == previous]
            for offset, kind in enumerate(order):
                party = chapter.key in {"friends", "dance", "games", "feast", "guests", "candids"}
                count = 1 if chapter.subjects else min(len(pool), 3 if not party else 4)
                if kind in {"full_bleed", "fold_span", "title", "panorama", "hero_quiet"}:
                    count = 1
                elif kind in {"pair", "hero_companion", "mixed_pair"}:
                    count = min(2, len(pool))
                built = layout_sheet(width, height, look, event_i * 50 + index * 3 + offset, kind, count, party)
                if not built:
                    continue
                name, rects, shapes = built
                if previous is not None and name == previous:
                    continue
                trial = _place_on(chapter, pool, rects, shapes, width, height, used, name, gaps)
                if trial and balanced(trial, width, height):
                    placed = trial
                    break
        if not placed and pool:
            from app.template_library.archetypes import _lead

            photo = pool[0]
            aspect = photo["image"].width / max(1, photo["image"].height)
            mode = {"candid": "bleed_tb", "traditional_candid": "title"}.get(look, "even")
            lead = _lead(width, height, 32 if look == "candid" else SAFE, aspect, mode)
            if lead is not None:
                name = {"candid": "fold_span", "traditional_candid": "title"}.get(look, "full_bleed")
                if name != previous:
                    trial = _place_on(chapter, pool, (lead,), ("rect",), width, height, used, name, gaps)
                    if trial and balanced(trial, width, height):
                        placed = trial
        if not placed:
            yield index, tuple()
            continue
        used.update(item["id"] for item in placed)
        previous = placed[0].get("archetype")
        yield index, placed


def fill_cell(event: str, look: str, width: int, height: int):
    """Fill all 50 layouts. A photograph is used once in the cell."""
    return tuple(placed for _index, placed in iter_album(event, look, width, height))


def sample_album(event: str, look: str, width: int, height: int) -> list[tuple[int, tuple]]:
    """Spreads that can be filled without repeating a photograph or leaving a frame empty."""
    return [(index, placed) for index, placed in iter_album(event, look, width, height) if placed]


def album_edit_plan(event: str, look: str, index: int) -> dict:
    """Hooks a later editor can call. Masks stay put when a frame is swapped."""
    story = STORIES[event]
    chapter, gaps = resolve_chapter(event, look, index)
    return {
        "event": event,
        "look": look,
        "index": index,
        "chapter": chapter.key,
        "chapter_label": chapter.label,
        "required_subjects": list(chapter.subjects),
        "subject_gaps": [dict(item) for item in gaps],
        "archetype_cycle": list(_PALETTE.get(look, ())),
        "swap_keeps_mask": True,
        "pin_role": True,
        "reflow_from_cut": True,
        "safe_mm": 10,
        "bleed_mm": 3,
        "story": [item.key for item in story],
    }


def edit_plan_for_template(event: str, look: str, index: int) -> dict:
    if event not in CONFIRMED_EVENTS or look not in LOOKS:
        raise KeyError((event, look))
    return album_edit_plan(event, look, index)
