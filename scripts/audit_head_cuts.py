"""Measure every placed catalog slot against the measured head box.

python -m scripts.audit_head_cuts --engine v1   # the library before this change
python -m scripts.audit_head_cuts               # the current engine
Writes fixtures/spread_library/reports/head-audit-<engine>.json and -failures.tsv
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.template_library.head_region import Head, crop_problems, window_report
from app.template_library.album_engine import subset_allowed
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER

REPORTS = ROOT / "fixtures" / "spread_library" / "reports"


def _registry() -> dict:
    rows = json.loads((ROOT / "fixtures" / "spread_library" / "photo_registry.json").read_text(encoding="utf-8"))
    return {row["file"]: row for row in rows}


def _v1_cells():
    from app.template_library.catalog_photos import assign_album
    from app.template_library.premium_catalog import legacy_catalog_spread as build_catalog_spread

    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    spreads = [build_catalog_spread(event, look, orientation, size, i) for i in range(1, 51)]
                    placed = assign_album(spreads)
                    rows = []
                    for spread, photos in zip(spreads, placed):
                        for slot, photo in zip(spread.slots, photos):
                            if photo is None:
                                rows.append((spread, slot, None, None, {}))
                            else:
                                rows.append((spread, slot, photo["file"], photo["crop"], {"top_pad": photo.get("top_pad") or 0}))
                    yield (event, look, orientation, size), rows


def _v2_cells():
    from app.template_library.album_engine import fill_cell

    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    cell = fill_cell(event, look, orientation, size)
                    rows = []
                    for page in cell.pages:
                        for slot, placed in zip(page.spread.slots, page.placed):
                            if placed is None:
                                rows.append((page.spread, slot, None, None, {}))
                            else:
                                rows.append((page.spread, slot, placed.file, placed.crop, {}))
                    yield (event, look, orientation, size), rows


def audit(engine: str) -> dict:
    registry = _registry()
    totals = collections.Counter()
    per_cell = []
    detail = []
    cells = _v1_cells() if engine == "v1" else _v2_cells()
    for key, rows in cells:
        used = collections.Counter()
        cell = collections.Counter()
        pages = collections.defaultdict(lambda: [0, 0])
        for spread, slot, file, crop, extra in rows:
            pages[spread.index][1] += 1
            if file is None:
                cell["empty_slots"] += 1
                continue
            pages[spread.index][0] += 1
            cell["placed_slots"] += 1
            used[file] += 1
            row = registry.get(file)
            if row is None:
                cell["unmeasured"] += 1
                continue
            heads = [Head.from_list(h) for h in row["heads"]]
            bad = False
            if row["problems"]:
                cell["source_defect_placed"] += 1
                detail.append([*key, spread.index, slot.slot_name, file, "source:" + ",".join(row["problems"])])
                bad = True
            if extra.get("top_pad", 0) > 0.001:
                cell["squashed_with_paper_band"] += 1
                detail.append([*key, spread.index, slot.slot_name, file, "squashed_with_paper_band"])
                bad = True
            box = row.get("content_box")
            if box and crop:
                bx, by, bw, bh = box
                x, y, w, h = crop
                tol = 0.02 * max(row["width"], row["height"])
                if x < bx - tol or y < by - tol or x + w > bx + bw + tol or y + h > by + bh + tol:
                    cell["blurred_padding_in_window"] += 1
                    detail.append([*key, spread.index, slot.slot_name, file, "blurred_padding_in_window"])
                    bad = True
            if heads:
                report = window_report(tuple(crop), heads)
                # Small optional frames may hold part of a group, if nobody is sliced.
                report["problems"] = crop_problems(tuple(crop), heads, engine == "v2" and subset_allowed(slot, spread))
                for problem in report["problems"]:
                    cell[problem] += 1
                if report["problems"]:
                    bad = True
                    detail.append([*key, spread.index, slot.slot_name, file, ",".join(report["problems"]) + f" headroom={report['headroom_face']}"])
            if bad:
                cell["slots_failing_head_gate"] += 1
        cell["reused_photos"] = sum(n - 1 for n in used.values() if n > 1)
        cell["full_pages"] = sum(1 for got, of in pages.values() if of and got == of)
        cell["empty_pages"] = sum(1 for got, _of in pages.values() if got == 0)
        cell["partial_pages"] = sum(1 for got, of in pages.values() if 0 < got < of)
        cell["distinct_photos"] = len(used)
        per_cell.append({"event": key[0], "look": key[1], "orientation": key[2], "size": key[3], **cell})
        totals.update(cell)
    return {"engine": engine, "totals": dict(totals), "cells": per_cell, "detail": detail}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", default="v2", choices=["v1", "v2"])
    args = parser.parse_args()
    result = audit(args.engine)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"head-audit-{args.engine}.json").write_text(json.dumps({k: v for k, v in result.items() if k != "detail"}, indent=1), encoding="utf-8")
    with (REPORTS / f"head-audit-{args.engine}-failures.tsv").open("w", encoding="utf-8") as handle:
        handle.write("event\tlook\torientation\tsize\tspread\tslot\tfile\tproblem\n")
        for row in result["detail"]:
            handle.write("\t".join(str(v) for v in row) + "\n")
    print(json.dumps(result["totals"], indent=1))


if __name__ == "__main__":
    main()
