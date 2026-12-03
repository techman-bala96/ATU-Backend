"""Cut a generated contact grid (2x2 or 3x3 photographs on white gutters) into separate files
and add them to fixtures/spread_library/sample_manifest_v2.json.

python -m scripts.split_sample_grid --queue grid_queue.json
Each queue entry: {"source": path, "grid": 2|3 (or "cols"/"rows" for a diptych), "event": "...", "looks": [...],
"panels": [{"chapter": "...", "kind": "people|detail", "category": "...", "roles": [...], "note": "..."}]}
Panels are listed row by row. A panel marked "skip" is not kept.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image

LIB = ROOT / "fixtures" / "spread_library"
MANIFEST = LIB / "sample_manifest_v2.json"


def _cuts(profile: np.ndarray, parts: int) -> list[tuple[int, int]]:
    """Panel spans along one axis, found from the bright gutters."""
    n = len(profile)
    bright = profile > 232
    spans = []
    edges = [0]
    for k in range(1, parts):
        centre = int(n * k / parts)
        window = range(max(0, centre - n // 12), min(n, centre + n // 12))
        rows = [i for i in window if bright[i]]
        if rows:
            edges.append((min(rows), max(rows) + 1))
        else:
            edges.append((centre - 2, centre + 2))
    edges.append(n)
    start = 0
    for k in range(1, parts):
        lo, hi = edges[k]
        spans.append((start, lo))
        start = hi
    spans.append((start, n))
    return spans


def split(path: Path, grid: int, cols_n: int | None = None, rows_n: int | None = None) -> list[Image.Image]:
    image = Image.open(path).convert("RGB")
    gray = np.asarray(image.convert("L")).astype(float)
    cols = _cuts(np.percentile(gray, 20, axis=0), cols_n or grid)
    rows = _cuts(np.percentile(gray, 20, axis=1), rows_n or grid)
    tiles = []
    for y0, y1 in rows:
        for x0, x1 in cols:
            inset_x = max(2, int((x1 - x0) * 0.006))
            inset_y = max(2, int((y1 - y0) * 0.006))
            tiles.append(_trim_blank(image.crop((x0 + inset_x, y0 + inset_y, x1 - inset_x, y1 - inset_y))))
    return tiles


def _trim_blank(tile: Image.Image) -> Image.Image:
    """Drop flat white bands the generator left inside a panel. They are not picture."""
    arr = np.asarray(tile.convert("L")).astype(float)
    def blank(line):
        return (line > 236).mean() > 0.97 and line.std() < 6
    top, bottom = 0, arr.shape[0]
    while top < bottom - 8 and blank(arr[top]):
        top += 1
    while bottom > top + 8 and blank(arr[bottom - 1]):
        bottom -= 1
    left, right = 0, arr.shape[1]
    while left < right - 8 and blank(arr[top:bottom, left]):
        left += 1
    while right > left + 8 and blank(arr[top:bottom, right - 1]):
        right -= 1
    pad = 2 if (top or left or bottom < arr.shape[0] or right < arr.shape[1]) else 0
    return tile.crop((left + pad if left else 0, top + pad if top else 0, right - pad if right < arr.shape[1] else right, bottom - pad if bottom < arr.shape[0] else bottom))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", required=True)
    args = parser.parse_args()
    queue = json.loads(Path(args.queue).read_text(encoding="utf-8"))
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else []
    known = {row["file"] for row in manifest}
    added = 0
    for entry in queue:
        tiles = split(Path(entry["source"]), entry["grid"], entry.get("cols"), entry.get("rows"))
        if len(tiles) != len(entry["panels"]):
            raise SystemExit(f"{entry['source']}: {len(tiles)} tiles, {len(entry['panels'])} panels")
        for number, (tile, panel) in enumerate(zip(tiles, entry["panels"]), start=1):
            if panel.get("skip"):
                continue
            name = f"v2-{entry['event']}-{entry['id']}-{number}.jpg"
            if name in known:
                continue
            tile.save(LIB / "sample_images" / name, quality=92)
            manifest.append(
                {
                    "file": name,
                    "category": panel.get("category", "detail" if panel["kind"] == "detail" else "group"),
                    "roles": panel.get("roles", []),
                    "events": [entry["event"]],
                    "chapters": {entry["event"]: [panel["chapter"], *panel.get("also", [])]},
                    "looks": entry["looks"],
                    "kind": panel["kind"],
                    "note": panel.get("note", ""),
                    "source": "synthetic",
                    "preview_only": True,
                }
            )
            known.add(name)
            added += 1
    MANIFEST.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"added {added}, manifest {len(manifest)}")


if __name__ == "__main__":
    main()
