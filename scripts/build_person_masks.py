"""Small person masks for every people photograph in the registry.

The face detector misses people whose face is turned or already cut by the file's edge.
Their body still shows in a person mask, so a window edge that runs through a person is
caught even without a face. Stored at 160 px on the long side, one bit per pixel.

python -m scripts.build_person_masks            # adds masks that are missing
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LIB = ROOT / "fixtures" / "spread_library"
OUT = LIB / "person_masks.npz"
LONG_SIDE = 160


def main() -> None:
    from rembg import new_session, remove

    rows = json.loads((LIB / "photo_registry.json").read_text(encoding="utf-8"))
    store = dict(np.load(OUT)) if OUT.exists() else {}
    session = new_session("u2net_human_seg")
    added = 0
    for row in rows:
        name = row["file"]
        if row.get("kind") != "people" or f"{name}|bits" in store:
            continue
        path = LIB / "sample_images" / name
        if not path.exists():
            continue
        with Image.open(path) as handle:
            image = handle.convert("RGB")
        image.thumbnail((512, 512))
        mask = remove(image, session=session, only_mask=True).convert("L")
        w, h = mask.size
        scale = LONG_SIDE / max(w, h)
        small = np.asarray(mask.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.Resampling.BILINEAR)) > 127
        store[f"{name}|bits"] = np.packbits(small)
        store[f"{name}|shape"] = np.array(small.shape, dtype=np.int32)
        added += 1
        if added % 25 == 0:
            np.savez_compressed(OUT, **store)
            print("masks", added, flush=True)
    np.savez_compressed(OUT, **store)
    print("added", added, "total", sum(1 for k in store if k.endswith("|bits")))


if __name__ == "__main__":
    main()
