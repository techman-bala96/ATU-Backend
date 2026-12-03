"""Measure every sample photograph once and write fixtures/spread_library/photo_registry.json.

For each file: face boxes (YuNet), a person mask (u2net human segmentation through
rembg when it is installed), the measured head box of every main face, source
defects, and which event chapters and looks the photograph may illustrate.

Run: python -m scripts.build_photo_registry
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2
import numpy as np
from PIL import Image

from app.subject_detect import detect_faces_pil
from app.template_library.head_region import classify_subjects, measure_heads, sharp_box, source_problems

LIB = ROOT / "fixtures" / "spread_library"
OUT = LIB / "photo_registry.json"
V2 = LIB / "sample_manifest_v2.json"


def _mask_session():
    try:
        from rembg import new_session
    except Exception:
        return None
    try:
        return new_session("u2net_human_seg")
    except Exception:
        return None


def _mask(session, image: Image.Image):
    if session is None:
        return None
    from rembg import remove

    small = image.copy()
    small.thumbnail((1024, 1024))
    mask = remove(small, session=session, only_mask=True).convert("L")
    return np.asarray(mask.resize(image.size, Image.Resampling.BILINEAR))


def _quality(image: Image.Image) -> dict:
    gray = cv2.cvtColor(np.asarray(image.convert("RGB")), cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, (512, int(512 * gray.shape[0] / gray.shape[1])))
    return {"blur": round(float(cv2.Laplacian(small, cv2.CV_64F).var()), 1), "luma": round(float(small.mean()), 1)}


CANDID_WORDS = ("candid", "laugh", "dance", "games", "walk", "fun", "playing")


def _legacy_looks(name: str, looks: set[str]) -> list[str]:
    """An unposed moment also belongs in the candid look."""
    looks = set(looks)
    if any(word in name for word in CANDID_WORDS):
        looks.add("candid")
    return sorted(looks)


def _legacy_rows() -> list[dict]:
    """Photographs from the first library, tagged by the rules that were checked by eye."""
    from app.template_library.cast import SAMPLES, _find, _generated_samples
    from app.template_library.catalog_photos import _chapter_matches, _hard_files, _looks_of
    from app.template_library.premium_catalog import load_taxonomy

    taxonomy = load_taxonomy()["events"]
    hard = _hard_files()
    rows = []
    seen = set()
    for spec in (*SAMPLES, *_generated_samples()):
        if spec.file in seen:
            continue
        path = _find(spec.file)
        if path is None or "sample_images" not in str(path):
            continue
        seen.add(spec.file)
        events = list(spec.events) or list(taxonomy)
        image = Image.open(path).convert("RGB")
        faces = detect_faces_pil(image)
        probe = {"name": spec.file.lower(), "category": spec.category, "roles": tuple(spec.roles), "faces": tuple(faces)}
        chapters = {}
        for event in events:
            if event not in taxonomy:
                continue
            hits = [
                ch["chapter"]
                for ch in taxonomy[event]["chapters"]
                if _chapter_matches(probe, ch["chapter"], ch["shot_type"], tuple(ch["subject_tags"]))
            ]
            if hits:
                chapters[event] = hits
        rows.append(
            {
                "file": spec.file,
                "category": spec.category,
                "roles": list(spec.roles),
                "events": [e for e in events if e in chapters],
                "chapters": chapters,
                "looks": _legacy_looks(spec.file.lower(), _looks_of({"name": spec.file.lower()})),
                "hard": spec.file in hard,
                "origin": "library_v1",
            }
        )
    return rows


def _v2_rows() -> list[dict]:
    if not V2.exists():
        return []
    rows = []
    for row in json.loads(V2.read_text(encoding="utf-8")):
        rows.append({**row, "hard": bool(row.get("hard")), "origin": "library_v2"})
    return rows


def build(keep: dict | None = None) -> list[dict]:
    session = _mask_session()
    out = []
    keep = keep or {}
    for row in (*_legacy_rows(), *_v2_rows()):
        if row["file"] in keep:
            out.append({**keep[row["file"]], **{k: row[k] for k in ("chapters", "looks", "events", "category", "roles") if k in row}})
            continue
        path = LIB / "sample_images" / row["file"]
        if not path.exists():
            continue
        image = Image.open(path).convert("RGB")
        width, height = image.size
        boxes = [(f.x, f.y, f.w, f.h) for f in detect_faces_pil(image)]
        mask = _mask(session, image)
        heads = measure_heads(mask, boxes)
        # fit-* and square-* files were widened with blurred copies of their own edges (see SOURCES.md).
        # Only those are trimmed: a plain wall or sky in a real frame is picture, not padding.
        padded = row["file"].startswith(("fit-", "square-"))
        content = sharp_box(np.asarray(image.convert("L"))) if padded else [0.0, 0.0, float(width), float(height)]
        heads = classify_subjects(heads, width, height, content)
        problems = source_problems(heads, width, height, content)
        quality = _quality(image)
        people = row.get("kind", "people" if row.get("category") not in {"detail", "ritual_item", "building"} else "detail")
        if people == "people" and not heads:
            problems.append("no_whole_face")
        if people == "people" and quality["blur"] < 20:
            problems.append("blurry")
        if quality["luma"] < 45:
            problems.append("too_dark")
        if row.get("hard"):
            problems.append("marked_unusable")
        person_box = None
        if mask is not None:
            ys, xs = np.where(mask > 127)
            if ys.size:
                person_box = [int(xs.min()), int(ys.min()), int(xs.max() - xs.min()), int(ys.max() - ys.min())]
        out.append(
            {
                **row,
                "kind": people,
                "width": width,
                "height": height,
                "faces": [[round(v, 1) for v in b] for b in boxes],
                "heads": [h.as_list() for h in heads],
                "person_box": person_box,
                "content_box": content,
                "mask_model": "u2net_human_seg" if mask is not None else None,
                "quality": quality,
                "problems": sorted(set(problems)),
            }
        )
        print(row["file"], len(heads), problems, flush=True)
    return out


def main() -> None:
    keep = {}
    if "--incremental" in sys.argv and OUT.exists():
        keep = {row["file"]: row for row in json.loads(OUT.read_text(encoding="utf-8"))}
    rows = build(keep)
    OUT.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    usable = sum(1 for r in rows if not r["problems"])
    print(f"{len(rows)} photographs, {usable} usable", flush=True)


if __name__ == "__main__":
    main()
