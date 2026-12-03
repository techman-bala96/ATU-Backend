"""Count people cut by placed windows, over every slot of every event, look, orientation and size.

A person counts as cut when their face shows in the window and any of these fail:
whole head with headroom, chin room, both shoulders' width inside, or (for guests)
the whole head in. A window asked to hold more people than its shape allows counts too.

python -m scripts.audit_people_cuts --placement legacy   # windows placed by the gate before this rule
python -m scripts.audit_people_cuts                      # windows placed by the current gate
Writes fixtures/spread_library/reports/people-audit-<placement>.json and -failures.tsv
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.template_library import head_region
from app.template_library.head_region import Head, crop_problems, window_report
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER

REPORTS = ROOT / "fixtures" / "spread_library" / "reports"


def people_cut(crop, heads, subset) -> tuple[int, list[str]]:
    """(people cut, problems) under the strict people rule, whatever gate placed the window."""
    saved = head_region.STRICT_PEOPLE
    head_region.STRICT_PEOPLE = True
    try:
        problems = crop_problems(crop, heads, subset)
        cx, cy, cw, ch = crop
        cut = 0
        for h in heads:
            gone = h.right <= cx or h.left >= cx + cw or h.chin <= cy or h.top >= cy + ch
            if gone:
                continue
            alone = window_report(crop, [h])["problems"]
            cut += bool(set(alone) - {"too_many_people"})
        return cut, problems
    finally:
        head_region.STRICT_PEOPLE = saved


def audit(placement: str) -> dict:
    from app.template_library import album_engine

    head_region.STRICT_PEOPLE = placement != "legacy"
    rows = {row["file"]: row for row in json.loads((ROOT / "fixtures/spread_library/photo_registry.json").read_text())}
    totals = collections.Counter()
    cells, detail = [], []
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    album_engine.fill_cell.cache_clear()
                    album_engine.chosen_pattern.cache_clear()
                    album_engine.design_spread.cache_clear()
                    cell = album_engine.fill_cell(event, look, orientation, size)
                    counts = collections.Counter(filled_spreads=cell.filled)
                    for page in cell.pages:
                        if page.review:
                            continue
                        for slot, placed in zip(page.spread.slots, page.placed):
                            counts["placed_slots"] += 1
                            row = rows.get(placed.file)
                            heads = [Head.from_list(h) for h in (row or {}).get("heads", [])]
                            if not heads:
                                continue
                            counts["people_windows"] += 1
                            subset = album_engine.subset_allowed(slot, page.spread)
                            cut, problems = people_cut(tuple(placed.crop), heads, subset)
                            if problems:
                                counts["windows_cutting_people"] += 1
                                counts["people_cut"] += max(cut, 1)
                                for p in problems:
                                    counts[p] += 1
                                detail.append([event, look, orientation, size, page.spread.index, slot.archetype, placed.file, ",".join(problems)])
                    cells.append({"event": event, "look": look, "orientation": orientation, "size": size, **counts})
                    totals.update(counts)
                    print(event, look, orientation, size, dict(counts), flush=True)
    return {"placement": placement, "totals": dict(totals), "cells": cells, "detail": detail}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--placement", default="current", choices=["legacy", "current"])
    args = parser.parse_args()
    result = audit(args.placement)
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"people-audit-{args.placement}.json").write_text(
        json.dumps({k: v for k, v in result.items() if k != "detail"}, indent=1), encoding="utf-8"
    )
    with (REPORTS / f"people-audit-{args.placement}-failures.tsv").open("w", encoding="utf-8") as handle:
        handle.write("event\tlook\torientation\tsize\tspread\tslot\tfile\tproblems\n")
        for row in result["detail"]:
            handle.write("\t".join(str(v) for v in row) + "\n")
    print(json.dumps(result["totals"], indent=1))


if __name__ == "__main__":
    main()
