#!/usr/bin/env python3
"""
Generate ≥50 multi-sheet album blueprint fixtures per event type.

Writes fixtures/template_library/<event>/<key>/{blueprint.json,meta.json,psd_layer_names.txt}

Usage:
  python -m scripts.generate_template_library
  python -m scripts.generate_template_library --count 50
  python -m scripts.generate_template_library --events wedding,reception
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.template_library.events import EVENT_KEYS, TEMPLATES_PER_EVENT
from app.template_library.generator import generate_all_library

OUT = ROOT / "fixtures" / "template_library"


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate ATU template library fixtures")
    parser.add_argument("--count", type=int, default=TEMPLATES_PER_EVENT, help="Templates per event")
    parser.add_argument(
        "--events",
        type=str,
        default="",
        help="Comma-separated event keys (default: all)",
    )
    parser.add_argument("--out", type=str, default=str(OUT), help="Output root")
    args = parser.parse_args()

    events = tuple(e.strip() for e in args.events.split(",") if e.strip()) or None
    if events:
        unknown = [e for e in events if e not in EVENT_KEYS]
        if unknown:
            raise SystemExit(f"Unknown events: {unknown}. Valid: {EVENT_KEYS}")

    out = Path(args.out)
    catalog = generate_all_library(out, count_per_event=args.count, events=events)
    print(json.dumps(catalog["totals"], indent=2))
    print("Per event:")
    for key, info in catalog["events"].items():
        print(
            f"  {key}: {info['template_count']} templates, "
            f"{info['sheet_count_sum']} sheets, {info['slot_count_sum']} slots"
        )
    print(f"Catalog: {out / 'catalog.json'}")


if __name__ == "__main__":
    main()
