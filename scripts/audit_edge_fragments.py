"""Count placed windows whose edge leaves a visible person fragment (mask-based gate).

python -m scripts.audit_edge_fragments --dump before.json     # save placements of the current engine
python -m scripts.audit_edge_fragments --check before.json    # judge saved placements with the current gate
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.template_library import album_engine as A
from app.template_library.head_region import Head

LOOKS = ("traditional", "candid", "traditional_candid")


def placements(event="wedding", orientation="landscape", size="15x28"):
    out = {}
    for look in LOOKS:
        cell = A.fill_cell(event, look, orientation, size)
        out[look] = [
            {"spread": pg.spread.index, "slot": i, "file": p.file, "crop": list(p.crop)}
            for pg in cell.pages for i, p in enumerate(pg.placed) if p
        ]
        out[look + "|filled"] = cell.filled
    return out


def judge(data):
    rows = {r["file"]: r for r in A.registry()}
    report = {}
    for look in LOOKS:
        bad = []
        for item in data[look]:
            row = rows[item["file"]]
            heads = [Head.from_list(h) for h in row["heads"]]
            if A.edge_cuts_person(row, tuple(item["crop"]), heads):
                bad.append(f"spread {item['spread']:02d} slot {item['slot']} {item['file']}")
        report[look] = {"filled": data.get(look + "|filled"), "slots": len(data[look]), "edge_fragment_cuts": len(bad), "where": bad}
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump")
    ap.add_argument("--check")
    args = ap.parse_args()
    if args.dump:
        Path(args.dump).write_text(json.dumps(placements()))
    if args.check:
        print(json.dumps(judge(json.loads(Path(args.check).read_text())), indent=1))


if __name__ == "__main__":
    main()
