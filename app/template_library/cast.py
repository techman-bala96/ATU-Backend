"""Choose one distinct sample photograph for every slot.

Slot types alternate, a photograph is used once per spread, and a photograph
is placed only when its faces and body fit that slot's shape.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image

from app.placement import SHAPE_MAX_FACES, fit_in_mask, primary_faces, visual_dhash_bytes, visually_same
from app.subject_detect import detect_faces_pil
from app.template_library.events import EVENT_PACKS
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS
from app.template_library.spread_layouts import slots_touch

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIRS = (
    ROOT / "fixtures" / "spread_library" / "sample_images",
    Path("/opt/cursor/artifacts/assets"),
)


@dataclass(frozen=True)
class Sample:
    file: str
    category: str
    roles: tuple[str, ...]
    events: tuple[str, ...]
    scenes: tuple[tuple[str, str], ...]

    def scene_for(self, event: str) -> str | None:
        for key, scene in self.scenes:
            if key == event:
                return scene
        return None


def _scene(event: str, key: str) -> tuple[str, str]:
    return event, key


# Categories are the slot types that must not sit next to the same type.
SAMPLES: tuple[Sample, ...] = (
    Sample("fit-couple-candid.jpg", "couple", ("bride", "groom"), ("wedding", "reception", "engagement"), (
        _scene("wedding", "muhurtham-couple"), _scene("reception", "stage-couple"), _scene("engagement", "couple"),
    )),
    Sample("fit-couple-walking.jpg", "couple", ("bride", "groom"), ("wedding", "reception", "engagement"), (
        _scene("wedding", "couple-outdoor"), _scene("reception", "first-dance"), _scene("engagement", "cover"),
    )),
    Sample("fit-couple-portrait-headroom.jpg", "couple", ("bride", "groom"), ("wedding", "reception", "engagement"), (
        _scene("wedding", "cover-couple"), _scene("reception", "cover"), _scene("engagement", "couple"),
    )),
    Sample("fit-bride-landscape-headroom.jpg", "bride", ("bride",), ("wedding", "reception", "engagement"), (
        _scene("wedding", "gr-bride"), _scene("reception", "bride-portrait"), _scene("engagement", "bride-portrait"),
    )),
    Sample("fit-bride-traditional.jpg", "bride", ("bride",), ("wedding", "reception", "engagement"), (
        _scene("wedding", "gr-bride"), _scene("reception", "bride-portrait"), _scene("engagement", "bride-portrait"),
    )),
    Sample("fit-groom-landscape-headroom.jpg", "groom", ("groom",), ("wedding", "reception", "engagement"), (
        _scene("wedding", "gr-groom"), _scene("reception", "groom-portrait"), _scene("engagement", "groom-portrait"),
    )),
    Sample("fit-groom-traditional.jpg", "groom", ("groom",), ("wedding", "reception", "engagement"), (
        _scene("wedding", "gr-groom"), _scene("reception", "groom-portrait"), _scene("engagement", "groom-portrait"),
    )),
    Sample("fit-couple-muhurtham.jpg", "ritual", ("bride", "groom"), ("wedding", "reception", "engagement"), (
        _scene("wedding", "saptapadi"), _scene("reception", "cake-cut"), _scene("engagement", "thamboolam"),
    )),
    Sample("fit-friends-candid.jpg", "group", ("bride", "groom", "friend", "friend_group"), ("wedding", "reception", "engagement"), (
        _scene("wedding", "friends-group"), _scene("reception", "friends"), _scene("engagement", "friends"),
    )),
    Sample("fit-family-group.jpg", "family", ("bride", "groom", "bride_father", "bride_mother", "groom_father", "groom_mother"), ("wedding", "reception", "engagement"), (
        _scene("wedding", "family-both-sides"), _scene("reception", "stage-family"), _scene("engagement", "family-both"),
    )),
    Sample("square-mandap-decor.jpg", "detail", (), (
        "wedding", "reception", "engagement", "housewarming", "retirement", "baby_shower", "valaikappu",
        "birthday", "corporate", "maternity", "upanayanam", "anniversary", "annaprasanam",
    ), (
        _scene("wedding", "decor-details"), _scene("reception", "decor"), _scene("engagement", "decor"),
        _scene("housewarming", "rooms"), _scene("retirement", "decor"), _scene("baby_shower", "decor"),
        _scene("valaikappu", "decor"), _scene("birthday", "decor"), _scene("corporate", "brand"),
        _scene("maternity", "detail"), _scene("upanayanam", "detail"), _scene("anniversary", "decor"),
        _scene("annaprasanam", "detail"),
    )),
    Sample("square-thaali-detail.jpg", "detail", (), (
        "wedding", "engagement", "anniversary", "baby_shower", "valaikappu", "birthday", "maternity",
        "corporate", "retirement", "upanayanam", "housewarming", "annaprasanam", "reception",
    ), (
        _scene("wedding", "decor-details"), _scene("engagement", "decor"), _scene("anniversary", "decor"),
        _scene("baby_shower", "decor"), _scene("valaikappu", "decor"), _scene("birthday", "decor"),
        _scene("maternity", "detail"), _scene("corporate", "brand"), _scene("retirement", "decor"),
        _scene("upanayanam", "detail"), _scene("housewarming", "rooms"), _scene("annaprasanam", "detail"),
        _scene("reception", "decor"),
    )),
    Sample("square-rice-bowl-detail.jpg", "detail", (), (
        "wedding", "annaprasanam", "housewarming", "maternity", "valaikappu", "birthday", "baby_shower",
        "corporate", "upanayanam", "reception", "engagement", "retirement", "anniversary",
    ), (
        _scene("wedding", "decor-details"), _scene("annaprasanam", "detail"), _scene("housewarming", "rooms"),
        _scene("maternity", "detail"), _scene("valaikappu", "decor"), _scene("birthday", "decor"),
        _scene("baby_shower", "decor"), _scene("corporate", "brand"), _scene("upanayanam", "detail"),
        _scene("reception", "decor"), _scene("engagement", "decor"), _scene("retirement", "decor"),
        _scene("anniversary", "decor"),
    )),
    Sample("fit-reception-stage.jpg", "couple", ("bride", "groom"), ("reception",), (
        _scene("reception", "stage-couple"),
    )),
    Sample("fit-emcee-one.jpg", "solo", ("emcee",), ("reception", "corporate", "retirement"), (
        _scene("reception", "emcee"), _scene("corporate", "emcee"), _scene("retirement", "speech"),
    )),
    Sample("square-engagement-rings.jpg", "detail", (), ("engagement", "wedding"), (
        _scene("engagement", "decor"), _scene("wedding", "decor-details"),
    )),
    Sample("fit-mother-maternity.jpg", "mother", ("expectant_mother",), ("baby_shower", "maternity", "valaikappu"), (
        _scene("baby_shower", "mother-hero"), _scene("maternity", "mother"), _scene("valaikappu", "hero-close"),
    )),
    Sample("fit-birthday-one-landscape.jpg", "honoree", ("birthday_person",), ("birthday",), (
        _scene("birthday", "cover"),
    )),
    Sample("fit-birthday-portrait.jpg", "honoree", ("birthday_person",), ("birthday",), (
        _scene("birthday", "honoree"),
    )),
    Sample("fit-birthday-person-portrait.jpg", "honoree", ("birthday_person",), ("birthday",), (
        _scene("birthday", "cover"),
    )),
    Sample("fit-birthday-cake.jpg", "ritual", ("birthday_person", "cake_helper"), ("birthday",), (
        _scene("birthday", "cake"),
    )),
    Sample("fit-birthday-friends.jpg", "group", ("birthday_person", "best_friend"), ("birthday",), (
        _scene("birthday", "friends"),
    )),
    Sample("fit-parents-formal.jpg", "family", ("birthday_person", "mother", "father"), ("birthday",), (
        _scene("birthday", "parents"),
    )),
    Sample("fit-corporate-stage.jpg", "group", ("ceo", "keynote_speaker", "emcee"), ("corporate",), (
        _scene("corporate", "keynote"),
    )),
    Sample("fit-corporate-team.jpg", "group", ("employee", "team_lead", "department_head", "ceo"), ("corporate", "retirement"), (
        _scene("corporate", "team"), _scene("retirement", "colleagues"),
    )),
    Sample("fit-retirement-honor.jpg", "ritual", ("retiree", "spouse", "award_presenter"), ("retirement",), (
        _scene("retirement", "award"),
    )),
    Sample("fit-upanayanam-boy.jpg", "honoree", ("vatu",), ("upanayanam",), (
        _scene("upanayanam", "vatu"),
    )),
    Sample("fit-upanayanam-family.jpg", "family", ("vatu", "father", "mother"), ("upanayanam",), (
        _scene("upanayanam", "parents"),
    )),
    Sample("fit-upanayanam-priest-boy.jpg", "ritual", ("vatu", "priest"), ("upanayanam",), (
        _scene("upanayanam", "blessing"),
    )),
    Sample("fit-upanayanam-three-landscape.jpg", "ritual", ("vatu", "priest", "father"), ("upanayanam",), (
        _scene("upanayanam", "guru"),
    )),
    Sample("fit-upanayanam-relatives.jpg", "group", ("vatu", "relative", "father", "mother"), ("upanayanam",), (
        _scene("upanayanam", "feast"),
    )),
    Sample("fit-housewarming-door.jpg", "couple", ("homeowner_a", "homeowner_b"), ("housewarming",), (
        _scene("housewarming", "entrance"),
    )),
    Sample("fit-anniversary-couple.jpg", "couple", ("spouse_a", "spouse_b"), ("anniversary",), (
        _scene("anniversary", "couple"),
    )),
    Sample("fit-annaprasanam-rice.jpg", "ritual", ("infant", "mother", "father"), ("annaprasanam",), (
        _scene("annaprasanam", "feeding"),
    )),
    Sample("fit-parents-holding-baby.jpg", "family", ("infant", "mother", "father"), ("annaprasanam",), (
        _scene("annaprasanam", "parents"),
    )),
    Sample("fit-baby-parents-landscape.jpg", "family", ("infant", "mother", "father"), ("annaprasanam",), (
        _scene("annaprasanam", "cover"),
    )),
    Sample("fit-grandparents-with-baby.jpg", "family", ("infant", "mother", "father"), ("annaprasanam",), (
        _scene("annaprasanam", "maternal"),
    )),
    Sample("fit-priest-ritual.jpg", "priest", ("priest",), ("wedding", "upanayanam", "housewarming"), (
        _scene("wedding", "priest-portrait"), _scene("upanayanam", "guru"), _scene("housewarming", "puja"),
    )),
    Sample("fit-reception-family-portrait.jpg", "family", ("bride", "groom", "bride_mother", "groom_mother"), ("reception", "engagement"), (
        _scene("reception", "stage-family"), _scene("engagement", "family-both"),
    )),
    Sample("fit-babyshower-friends-portrait.jpg", "group", ("expectant_mother", "friend_of_mother"), ("baby_shower", "valaikappu"), (
        _scene("baby_shower", "friends"), _scene("valaikappu", "friends"),
    )),
    Sample("fit-maternity-couple-portrait.jpg", "couple", ("expectant_mother", "partner"), ("maternity", "baby_shower"), (
        _scene("maternity", "couple"), _scene("baby_shower", "couple"),
    )),
    Sample("fit-retiree-portrait.jpg", "honoree", ("retiree",), ("retirement",), (
        _scene("retirement", "retiree"),
    )),
    Sample("fit-anniversary-wife-portrait.jpg", "solo", ("spouse_a",), ("anniversary",), (
        _scene("anniversary", "portrait"),
    )),
    Sample("fit-housewarming-couple-portrait.jpg", "couple", ("homeowner_a", "homeowner_b"), ("housewarming",), (
        _scene("housewarming", "entrance"),
    )),
    Sample("fit-birthday-family-portrait.jpg", "family", ("birthday_person", "mother", "father"), ("birthday",), (
        _scene("birthday", "parents"),
    )),
    Sample("fit-ceo-portrait.jpg", "leader", ("ceo",), ("corporate",), (
        _scene("corporate", "keynote"),
    )),
    Sample("fit-corporate-colleague-portrait.jpg", "guest", ("employee",), ("corporate",), (
        _scene("corporate", "colleague"),
    )),
    Sample("fit-babyshower-mother-landscape.jpg", "mother", ("expectant_mother",), ("baby_shower", "maternity", "valaikappu"), (
        _scene("baby_shower", "mother-hero"), _scene("maternity", "mother"), _scene("valaikappu", "hero-close"),
    )),
    Sample("fit-valaikappu-women-landscape.jpg", "group", ("expectant_mother", "grandmother", "aunt"), ("valaikappu", "baby_shower"), (
        _scene("valaikappu", "women"), _scene("baby_shower", "friends"),
    )),
    Sample("fit-retiree-honor-landscape.jpg", "ritual", ("retiree", "award_presenter"), ("retirement",), (
        _scene("retirement", "award"),
    )),
    Sample("fit-anniversary-couple-landscape.jpg", "couple", ("spouse_a", "spouse_b"), ("anniversary",), (
        _scene("anniversary", "couple"),
    )),
    Sample("fit-maternity-walk-landscape.jpg", "couple", ("expectant_mother", "partner"), ("maternity", "baby_shower", "valaikappu"), (
        _scene("maternity", "couple"), _scene("baby_shower", "couple"), _scene("valaikappu", "partner"),
    )),
    Sample("fit-upanayanam-parents-landscape.jpg", "family", ("vatu", "father", "mother"), ("upanayanam",), (
        _scene("upanayanam", "parents"),
    )),
    Sample("fit-annaprasanam-baby-portrait.jpg", "baby", ("infant", "mother"), ("annaprasanam",), (
        _scene("annaprasanam", "mother-baby"),
    )),
    Sample("fit-valaikappu-mother-portrait.jpg", "mother", ("expectant_mother",), ("valaikappu", "baby_shower", "maternity"), (
        _scene("valaikappu", "hero-close"), _scene("baby_shower", "mother-hero"), _scene("maternity", "mother"),
    )),
    Sample("fit-babyshower-family-landscape.jpg", "family", ("expectant_mother", "mother_of_expectant", "partner"), ("baby_shower", "valaikappu", "maternity"), (
        _scene("baby_shower", "maternal"), _scene("valaikappu", "trio"), _scene("maternity", "toddler"),
    )),
    Sample("fit-birthday-stage-landscape.jpg", "honoree", ("birthday_person",), ("birthday",), (
        _scene("birthday", "cover"),
    )),
    Sample("fit-birthday-friends-wide.jpg", "group", ("birthday_person", "best_friend"), ("birthday",), (
        _scene("birthday", "friends"),
    )),
    Sample("fit-retirement-couple-wide.jpg", "couple", ("retiree", "spouse"), ("retirement",), (
        _scene("retirement", "spouse"),
    )),
    Sample("fit-retirement-couple-portrait.jpg", "couple", ("retiree", "spouse"), ("retirement",), (
        _scene("retirement", "spouse"),
    )),
    Sample("fit-retiree-solo-wide.jpg", "honoree", ("retiree",), ("retirement",), (
        _scene("retirement", "retiree"),
    )),
    Sample("fit-retirement-guest-portrait.jpg", "guest", ("guest_of_honour",), ("retirement",), (
        _scene("retirement", "guest"),
    )),
    Sample("fit-housewarming-family-wide.jpg", "family", ("homeowner_a", "homeowner_b", "children"), ("housewarming",), (
        _scene("housewarming", "kids"),
    )),
    Sample("fit-housewarming-solo-portrait.jpg", "solo", ("homeowner_b",), ("housewarming",), (
        _scene("housewarming", "kitchen"),
    )),
    Sample("fit-housewarming-solo-wide.jpg", "solo", ("homeowner_b",), ("housewarming",), (
        _scene("housewarming", "kitchen"),
    )),
    Sample("fit-housewarming-elder-portrait.jpg", "guest", ("elder",), ("housewarming",), (
        _scene("housewarming", "elder-portrait"),
    )),
    Sample("fit-upanayanam-mother-portrait.jpg", "mother", ("mother",), ("upanayanam",), (
        _scene("upanayanam", "mother-portrait"),
    )),
    Sample("fit-anniversary-friends-wide.jpg", "group", ("spouse_a", "spouse_b", "close_friend"), ("anniversary",), (
        _scene("anniversary", "friends"),
    )),
    Sample("fit-anniversary-solo-wide.jpg", "solo", ("spouse_a",), ("anniversary",), (
        _scene("anniversary", "portrait"),
    )),
    Sample("fit-anniversary-husband-portrait.jpg", "solo", ("spouse_b",), ("anniversary",), (
        _scene("anniversary", "spouse-b"),
    )),
    Sample("fit-annaprasanam-family-wide.jpg", "family", ("infant", "mother", "father"), ("annaprasanam",), (
        _scene("annaprasanam", "parents"),
    )),
    Sample("fit-annaprasanam-baby-wide.jpg", "baby", ("infant", "mother"), ("annaprasanam",), (
        _scene("annaprasanam", "mother-baby"),
    )),
    Sample("fit-annaprasanam-grandparents-portrait.jpg", "family", ("infant", "mother", "father"), ("annaprasanam",), (
        _scene("annaprasanam", "maternal"),
    )),
    Sample("fit-corporate-pair-portrait.jpg", "pair", ("award_recipient", "award_presenter"), ("corporate",), (
        _scene("corporate", "award"),
    )),
    Sample("fit-corporate-speaker-landscape.jpg", "leader", ("ceo",), ("corporate",), (
        _scene("corporate", "keynote"),
    )),
)


def _find(name: str) -> Path | None:
    for folder in SAMPLE_DIRS:
        path = folder / name
        if path.exists():
            return path
    return None


def _dhash(image: Image.Image) -> int:
    small = image.convert("L").resize((9, 8), Image.Resampling.BOX)
    return visual_dhash_bytes(small.tobytes(), 9, 8)


@lru_cache(maxsize=1)
def _pool() -> tuple[dict, ...]:
    loaded = []
    for spec in SAMPLES:
        path = _find(spec.file)
        if path is None:
            continue
        with Image.open(path) as handle:
            image = handle.convert("RGB")
        faces = primary_faces(detect_faces_pil(image))
        loaded.append({
            "id": spec.file,
            "spec": spec,
            "image": image,
            "faces": faces,
            "hash": _dhash(image),
            "scenes": dict(spec.scenes),
        })
    return tuple(loaded)


def _injection(seed: int, items: list[str], count: int) -> list[str]:
    pool = list(items)
    chosen: list[str] = []
    while len(chosen) < count:
        if not pool:
            pool = list(items)
        seed, index = divmod(seed, len(pool))
        chosen.append(pool.pop(index))
    return chosen


def _must_include(event: str) -> str | None:
    return {
        "wedding": "ritual",
        "reception": "couple",
        "engagement": "couple",
        "birthday": "honoree",
        "annaprasanam": "family",
        "upanayanam": "honoree",
        "maternity": "mother",
        "baby_shower": "mother",
        "valaikappu": "mother",
    }.get(event)


def _categories(event: str) -> list[str]:
    found = []
    for photo in _pool():
        if event not in photo["spec"].events:
            continue
        if photo["spec"].category not in found:
            found.append(photo["spec"].category)
    required = _must_include(event)
    if required and required in found:
        found.remove(required)
        found.insert(0, required)
    return found


def _scene_ok(photo: dict, event: str) -> bool:
    scene_key = photo["scenes"].get(event)
    if not scene_key:
        return False
    pack = EVENT_PACKS[event]
    scene = next((item for item in pack.scenes if item.key == scene_key), None)
    if scene is None:
        return False
    count = len(photo["faces"])
    if not (scene.min_faces <= count <= max(scene.max_faces, scene.min_faces)):
        return False
    photo_roles = set(photo["spec"].roles)
    scene_roles = set(scene.roles)
    if scene_roles and not (scene_roles & photo_roles) and photo_roles:
        return False
    needed = scene_roles & set(pack.principals)
    if needed and not needed <= photo_roles:
        return False
    return True


_SHAPE_MENU = {
    "bride": ("circle", "oval", "arch"),
    "groom": ("circle", "oval", "arch"),
    "solo": ("circle", "arch", "oval"),
    "mother": ("arch", "oval", "circle"),
    "honoree": ("arch", "circle", "oval"),
    "leader": ("circle", "arch"),
    "priest": ("arch", "circle"),
    "baby": ("circle", "oval"),
    "couple": ("oval", "arch", "rounded"),
    "ritual": ("arch", "oval", "rounded"),
    "family": ("rounded", "hexagon", "rect"),
    "group": ("rect", "hexagon"),
    "detail": ("diamond", "hexagon", "rounded"),
}


def shapes_for(category: str, face_count: int, salt: int) -> list[str]:
    """Shapes that suit this slot, curved ones first, rectangle as the last resort."""
    menu = list(_SHAPE_MENU.get(category, ("rect",)))
    allowed = [shape for shape in menu if face_count <= SHAPE_MAX_FACES.get(shape, 30)]
    if "rect" not in allowed:
        allowed.append("rect")
    if not allowed:
        return ["rect"]
    turn = salt % len(allowed)
    return allowed[turn:] + allowed[:turn]


def _fit_shape(photo: dict, rect: tuple[int, int, int, int], salt: int):
    _x, _y, width, height = rect
    for shape in shapes_for(photo["spec"].category, len(photo["faces"]), salt):
        crop = fit_in_mask(photo["image"].width, photo["image"].height, photo["faces"], width, height, shape)
        if crop is not None:
            return shape, crop
    return None


def _fits(photo: dict, rect: tuple[int, int, int, int], salt: int = 0) -> bool:
    return _fit_shape(photo, rect, salt) is not None


def _neighbors(rects: tuple[tuple[int, int, int, int], ...]) -> list[list[int]]:
    neigh = [[] for _ in rects]
    for i, left in enumerate(rects):
        for j in range(i + 1, len(rects)):
            if slots_touch(left, rects[j]):
                neigh[i].append(j)
                neigh[j].append(i)
    return neigh


def _conflict(seq: tuple[str, ...], neigh: list[list[int]]) -> bool:
    for index, others in enumerate(neigh):
        for other in others:
            if other > index and seq[index] == seq[other]:
                return True
    return False


def _iter_sequences(
    categories: list[str],
    count: int,
    neigh: list[list[int]],
    copies: dict[str, int],
):
    """Distinct slot-type orders. Neighbours never share a type. Capped so a cell stays fast."""
    seen: set[tuple[str, ...]] = set()
    for rank in range(3600):
        seq: list[str] = []
        remaining = dict(copies)
        value = rank
        for slot in range(count):
            options = [
                category
                for category in categories
                if remaining.get(category, 0) > 0
                and all(seq[other] != category for other in neigh[slot] if other < len(seq))
            ]
            if not options:
                seq = []
                break
            value, pick = divmod(value, len(options))
            category = options[pick]
            seq.append(category)
            remaining[category] -= 1
        if len(seq) != count:
            continue
        key = tuple(seq)
        if key in seen or _conflict(key, neigh):
            continue
        seen.add(key)
        yield key
        if len(seen) >= 400:
            break


def _place_sequence(seq, rects, photos, neigh, salt: int = 0) -> list[dict] | None:
    chosen: list[dict | None] = [None] * len(rects)
    used: set[str] = set()
    hashes: list[int] = []
    ordered = photos[salt % len(photos):] + photos[: salt % len(photos)] if photos else photos
    for slot, category in enumerate(seq):
        placed = None
        for photo in ordered:
            if photo["spec"].category != category or photo["id"] in used:
                continue
            fitted = _fit_shape(photo, rects[slot], salt + slot)
            if fitted is None:
                continue
            if any(visually_same(photo["hash"], prev) for prev in hashes):
                continue
            if any(chosen[other] and chosen[other]["spec"].category == category for other in neigh[slot]):
                continue
            shape, _crop = fitted
            placed = {**photo, "shape": shape}
            break
        if placed is None:
            return None
        chosen[slot] = placed
        used.add(placed["id"])
        hashes.append(placed["hash"])
    return list(chosen)  # type: ignore[arg-type]


def _search(event: str, rects, photos: list[dict], seed: int, banned: set[tuple[str, ...]]) -> list[dict] | None:
    categories = _categories(event)
    if not categories:
        return None
    target = _injection(seed, categories, len(rects))
    required = _must_include(event)
    if required and required in categories and required not in target:
        target[-1] = required
    order = list(range(len(rects)))
    # Prefer the salted sequence, then any other category that still fits.
    neigh = _neighbors(rects)

    can_require = False
    if required:
        can_require = any(
            photo["spec"].category == required and _fits(photo, rect)
            for photo in photos
            for rect in rects
        )

    def bt(slot: int, used_ids: set[str], used_hash: list[int], chosen: list[dict | None]) -> list[dict] | None:
        if slot == len(rects):
            seq = tuple(item["spec"].category for item in chosen)  # type: ignore[index]
            if seq in banned:
                return None
            if can_require and required not in seq:
                return None
            return list(chosen)  # type: ignore[arg-type]
        prefs = [target[slot]] + [cat for cat in categories if cat != target[slot]]
        for category in prefs:
            for photo in photos:
                if photo["spec"].category != category or photo["id"] in used_ids:
                    continue
                if not _scene_ok(photo, event) or not _fits(photo, rects[slot]):
                    continue
                if any(visually_same(photo["hash"], prev) for prev in used_hash):
                    continue
                if any(chosen[n] and chosen[n]["spec"].category == category for n in neigh[slot]):
                    continue
                chosen[slot] = photo
                used_ids.add(photo["id"])
                used_hash.append(photo["hash"])
                found = bt(slot + 1, used_ids, used_hash, chosen)
                if found is not None:
                    return found
                used_hash.pop()
                used_ids.remove(photo["id"])
                chosen[slot] = None
        return None

    return bt(0, set(), [], [None] * len(rects))


@lru_cache(maxsize=None)
def assign_cell(event: str, look: str, width: int, height: int) -> tuple[tuple[dict, ...], ...]:
    """One photograph list per template index (1..50) for this page."""
    from app.template_library.spread_layouts import layout_rect, _layout_code

    photos = [photo for photo in _pool() if event in photo["spec"].events and _scene_ok(photo, event)]
    categories = _categories(event)
    banned: set[tuple[str, ...]] = set()
    banned_shapes: set[tuple[tuple[str, str], ...]] = set()
    layouts = [layout_rect(width, height, _layout_code(event, look, index)) for index in range(1, 51)]
    # Fill the spreads whose shape accepts the fewest photographs first, so a
    # rare sequence is not spent on an easy page.
    flexibility = []
    for index, rects in enumerate(layouts):
        fits = sum(any(_fits(photo, rect) for rect in rects) for photo in photos)
        flexibility.append((fits, index))
    order = [index for _fits_count, index in sorted(flexibility)]
    chosen_rows: list[tuple[dict, ...] | None] = [None] * 50
    required = _must_include(event)
    for index in order:
        rects = layouts[index]
        neigh = _neighbors(rects)
        can_require = False
        if required:
            can_require = any(
                photo["spec"].category == required and _fits(photo, rect)
                for photo in photos
                for rect in rects
            )
        placed = None
        copies = {}
        usable = []
        for category in categories:
            fitting = [
                photo
                for photo in photos
                if photo["spec"].category == category and any(_fit_shape(photo, rect, index) for rect in rects)
            ]
            if not fitting:
                continue
            copies[category] = len(fitting)
            usable.append(category)
        sequences = list(_iter_sequences(usable, len(rects), neigh, copies))
        for salt in (index, index + 19, index + 47, index + 91, index + 130, index + 177):
            for seq in sequences:
                if can_require and required not in seq:
                    continue
                if salt == index and seq in banned:
                    continue
                placed_list = _place_sequence(seq, rects, photos, neigh, salt=salt)
                if placed_list is None:
                    continue
                signature = tuple(
                    (item["spec"].category, item["shape"], item["id"]) for item in placed_list
                )
                if signature in banned_shapes:
                    continue
                placed = placed_list
                banned.add(seq)
                banned_shapes.add(signature)
                break
            if placed is not None:
                break
        if placed is None:
            for seq in sequences:
                if can_require and required not in seq:
                    continue
                placed_list = _place_sequence(seq, rects, photos, neigh, salt=index + 200)
                if placed_list is not None:
                    placed = placed_list
                    break
        if placed is None:
            raise RuntimeError(
                f"No face-safe varied cast for {event} {look} {width}x{height} #{index + 1} "
                f"slots={len(rects)}"
            )
        chosen_rows[index] = tuple(placed)
    return tuple(chosen_rows)  # type: ignore[return-value]


def kind_for(category: str, look: str) -> str:
    if category == "detail":
        return "detail"
    if category == "ritual":
        return "ritual"
    if category in {"couple", "family"}:
        return "hero"
    if category == "group":
        return "candid" if look == "candid" else "group"
    if look == "candid":
        return "candid"
    return "portrait"
