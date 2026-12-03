"""Filled album previews.

Print PSDs keep empty slots. These previews paste licensed-or-generated sample
photographs into the slots so a Gambit can be judged as a real album page.
Sources are listed in fixtures/spread_library/SOURCES.md.
"""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from app.template_library.spread_library import SpreadTemplate

ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = ROOT / "fixtures" / "spread_library" / "sample_images"
FALLBACK_DIR = Path("/opt/cursor/artifacts/assets")

EVENT_HERO = {
    "wedding": ("couple-muhurtham.jpg", "couple-candid.jpg"),
    "reception": ("reception-stage.jpg", "couple-candid.jpg"),
    "engagement": ("engagement-rings.jpg", "couple-candid.jpg"),
    "baby_shower": ("mother-maternity.jpg", "mother-maternity.jpg"),
    "valaikappu": ("valaikappu-bangles.jpg", "valaikappu-bangles.jpg"),
    "birthday": ("birthday-portrait.jpg", "birthday-cake.jpg"),
    "corporate": ("corporate-stage.jpg", "corporate-team.jpg"),
    "maternity": ("mother-maternity.jpg", "mother-maternity.jpg"),
    "retirement": ("retirement-honor.jpg", "retirement-honor.jpg"),
    "upanayanam": ("upanayanam-family.jpg", "upanayanam-family.jpg"),
    "housewarming": ("housewarming-door.jpg", "housewarming-door.jpg"),
    "anniversary": ("anniversary-couple.jpg", "anniversary-couple.jpg"),
    "annaprasanam": ("annaprasanam-rice.jpg", "baby-portrait.jpg"),
}

ROLE_FILE = {
    "bride": "bride-traditional.jpg",
    "groom": "groom-traditional.jpg",
    "priest": "priest-ritual.jpg",
    "birthday_person": "birthday-portrait.jpg",
    "expectant_mother": "mother-maternity.jpg",
    "infant": "baby-portrait.jpg",
    "vatu": "upanayanam-family.jpg",
    "retiree": "retirement-honor.jpg",
    "ceo": "corporate-stage.jpg",
    "keynote_speaker": "corporate-stage.jpg",
    "spouse_a": "anniversary-couple.jpg",
    "spouse_b": "anniversary-couple.jpg",
    "homeowner_a": "housewarming-door.jpg",
    "homeowner_b": "housewarming-door.jpg",
}


def _find(name: str) -> Path | None:
    for folder in (SAMPLE_DIR, FALLBACK_DIR):
        path = folder / name
        if path.exists():
            return path
    return None


@lru_cache(maxsize=64)
def _open_sample(name: str) -> Image.Image | None:
    path = _find(name)
    if path is None:
        return None
    with Image.open(path) as handle:
        return handle.convert("RGB")


def _choose_file(template: SpreadTemplate, roles: list[str], shot: str, index: int) -> str:
    event = template.event_key
    formal, candid = EVENT_HERO.get(event, ("couple-muhurtham.jpg", "couple-candid.jpg"))
    if event == "birthday":
        cycle = ["birthday-cake.jpg", "birthday-portrait.jpg", "friends-candid.jpg", "family-group.jpg"]
        if "mother" in set(roles) or "father" in set(roles):
            return "parents-formal.jpg"
        if shot == "detail":
            return "birthday-cake.jpg"
        return cycle[index % len(cycle)]
    if shot == "detail" or not roles:
        if event in {"engagement"}:
            return "engagement-rings.jpg"
        if event in {"valaikappu"}:
            return "thaali-detail.jpg"
        if event in {"birthday"}:
            return "birthday-cake.jpg"
        if event in {"housewarming"}:
            return "housewarming-door.jpg"
        if event in {"annaprasanam"}:
            return "baby-portrait.jpg"
        return "mandap-decor.jpg" if event in {"wedding", "reception"} else formal
    role_set = set(roles)
    if shot == "candid" and len(role_set) >= 3:
        return "friends-candid.jpg" if event not in {"corporate", "retirement"} else "corporate-team.jpg"
    if "bride" in role_set and "groom" in role_set:
        return candid if shot == "candid" or template.look == "candid" else formal
    if role_set <= {"bride"} or role_set == {"bride"}:
        return "bride-traditional.jpg"
    if role_set <= {"groom"}:
        return "groom-traditional.jpg"
    if "priest" in role_set and shot == "ritual":
        return "priest-ritual.jpg"
    if "infant" in role_set and len(role_set) == 1:
        return "baby-portrait.jpg"
    for role in roles:
        if role in ROLE_FILE:
            return ROLE_FILE[role]
    if len(role_set) >= 4:
        return "family-group.jpg"
    if "mother" in role_set or "father" in role_set:
        return "parents-formal.jpg"
    return candid if shot == "candid" else formal


def _cover(image: Image.Image, width: int, height: int, shift: float) -> Image.Image:
    scale = max(width / image.width, height / image.height)
    resized = image.resize(
        (max(1, int(image.width * scale)), max(1, int(image.height * scale))),
        Image.Resampling.LANCZOS,
    )
    center_x = (resized.width - width) * (0.5 + 0.35 * shift)
    center_y = (resized.height - height) * (0.5 - 0.25 * shift)
    left = min(max(0, int(center_x)), max(0, resized.width - width))
    top = min(max(0, int(center_y)), max(0, resized.height - height))
    return resized.crop((left, top, left + width, top + height))


def render_filled_preview(template: SpreadTemplate, *, longest: int = 1400) -> bytes:
    scale = min(1.0, longest / max(template.width, template.height))
    width = max(1, int(template.width * scale))
    height = max(1, int(template.height * scale))
    if template.look == "candid":
        paper = (244, 244, 242)
        mat = (28, 28, 28)
    elif template.look == "traditional_candid":
        paper = (236, 228, 216)
        mat = (92, 28, 36)
    else:
        paper = (92, 24, 32)
        mat = (196, 154, 74)
    page = Image.new("RGB", (width, height), paper)
    draw = ImageDraw.Draw(page)
    margin = max(8, int(0.012 * width))
    draw.rectangle((margin, margin, width - margin, height - margin), outline=mat, width=max(2, margin // 3))
    for index, slot in enumerate(template.slots):
        x = int(slot.x * scale)
        y = int(slot.y * scale)
        w = max(1, int(slot.w * scale))
        h = max(1, int(slot.h * scale))
        filename = _choose_file(
            template,
            list(slot.metadata.get("roles") or []),
            slot.shot_type,
            index,
        )
        photo = _open_sample(filename)
        if photo is None:
            tile = Image.new("RGB", (w, h), (176, 164, 148))
        else:
            shift = -1.0 + (2.0 * index / max(1, len(template.slots) - 1))
            tile = _cover(photo, w, h, shift)
        page.paste(tile, (x, y))
        draw.rectangle((x, y, x + w - 1, y + h - 1), outline=mat, width=max(1, margin // 5))
    buffer = BytesIO()
    page.save(buffer, format="JPEG", quality=86, optimize=True)
    return buffer.getvalue()
