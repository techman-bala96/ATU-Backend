"""Write one defect row per spread that fails the head, strip, empty-page, or reuse rules."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.template_library.catalog_photos import assign_album, rejected_assets
from app.template_library.head_gate import slot_is_narrow
from app.template_library.premium_catalog import legacy_catalog_spread as build_catalog_spread
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER

OUT = ROOT / "fixtures" / "spread_library" / "reports" / "catalog-defects.tsv"


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = ["event\tlook\torientation\tsize\tindex\tchapter\tslot\tfile\tdefect"]
    counts: dict[str, int] = {}
    for item in rejected_assets():
        for problem in item["problems"]:
            lines.append(f"-\t-\t-\t-\t0\tasset\t-\t{item['file']}\t{problem}")
            counts[problem] = counts.get(problem, 0) + 1
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                for size in SIZE_ORDER:
                    spreads = [build_catalog_spread(event, look, orientation, size, index) for index in range(1, 51)]
                    seen: set[str] = set()
                    for spread, placed in zip(spreads, assign_album(spreads)):
                        if all(photo is None for photo in placed):
                            lines.append(f"{event}\t{look}\t{orientation}\t{size}\t{spread.index}\t{spread.chapter}\t-\t-\tnear_empty_spread")
                            counts["near_empty_spread"] = counts.get("near_empty_spread", 0) + 1
                            continue
                        for slot, photo in zip(spread.slots, placed):
                            if photo is None:
                                lines.append(f"{event}\t{look}\t{orientation}\t{size}\t{spread.index}\t{spread.chapter}\t{slot.slot_name}\t-\tunfilled_slot")
                                counts["unfilled_slot"] = counts.get("unfilled_slot", 0) + 1
                                continue
                            if slot_is_narrow(slot.w, slot.h, spread.width, spread.height):
                                lines.append(f"{event}\t{look}\t{orientation}\t{size}\t{spread.index}\t{spread.chapter}\t{slot.slot_name}\t{photo['file']}\tnarrow_slot")
                                counts["narrow_slot"] = counts.get("narrow_slot", 0) + 1
                            if photo["file"] in seen:
                                lines.append(f"{event}\t{look}\t{orientation}\t{size}\t{spread.index}\t{spread.chapter}\t{slot.slot_name}\t{photo['file']}\treused_photo")
                                counts["reused_photo"] = counts.get("reused_photo", 0) + 1
                            seen.add(photo["file"])
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT)
    for key in sorted(counts):
        print(f"{key}\t{counts[key]}")


if __name__ == "__main__":
    main()
