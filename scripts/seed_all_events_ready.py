#!/usr/bin/env python3
"""
One-command AGI readiness seed for ALL product event types.

Seeds:
  1. Real Drive 15×28 geometries × every event × Traditional|Candid
     (5 sheets each; needs_briefing — source of truth)
  2. SAMPLE demo templates (optional; primary events with authored briefs)
  3. LIBRARY generator volume (~50 multi-sheet / event) when --with-library

Usage:
  python -m scripts.seed_all_events_ready
  python -m scripts.seed_all_events_ready --force
  python -m scripts.seed_all_events_ready --with-library
  python -m scripts.seed_all_events_ready --with-library --force --no-sample
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.real_psd_pack.expand import (
    STYLE_FAMILIES,
    build_all_events_catalog,
    materialize_all_events_catalog,
)
from app.template_library.events import EVENT_KEYS, TEMPLATES_PER_EVENT


def _counts_table(catalog: dict) -> list[dict]:
    rows: list[dict] = []
    for event in catalog.get("events") or []:
        for family in catalog.get("style_families") or STYLE_FAMILIES:
            cell = (
                (catalog.get("matrix") or {})
                .get(event, {})
                .get(family, {})
                .get("15x28", {})
            )
            rows.append(
                {
                    "event": event,
                    "style_family": family,
                    "sheet_size": "15x28",
                    "resolution_dpi": cell.get("resolution_dpi", 300),
                    "bit_depth": cell.get("bit_depth", 16),
                    "templates": cell.get("templates", 0),
                    "slots": cell.get("slots", 0),
                    "source": "real_psd_geometry",
                }
            )
    return rows


async def _run(*, force: bool, with_library: bool, with_sample: bool) -> dict:
    from scripts.seed_real_psd_pack import _seed_all_events

    catalog = materialize_all_events_catalog()
    real_ids = await _seed_all_events(force=force, event=None, family=None)

    sample_result: dict | None = None
    if with_sample:
        from scripts.seed_sample_templates import seed as seed_samples

        sample_ids = await seed_samples(force=force)
        sample_result = {"seeded": len(sample_ids), "ids": sample_ids}

    library_result: dict | None = None
    if with_library:
        from scripts.seed_template_library import seed as seed_library

        library_result = await seed_library(
            force=force, event=None, generate=True
        )

    return {
        "events": list(EVENT_KEYS),
        "style_families": list(STYLE_FAMILIES),
        "real_psd_pack": {
            "seeded": len(real_ids),
            "template_count": catalog["template_count"],
            "slot_count_total": catalog["slot_count_total"],
            "templates_per_event_style_size": catalog["templates_per_event_style_size"],
            "sheet_size": "15x28",
            "resolution_dpi": 300,
            "bit_depth": 16,
        },
        "counts_table": _counts_table(catalog),
        "sample": sample_result,
        "library": library_result,
        "library_volume_target_per_event": TEMPLATES_PER_EVENT,
        "how_to_seed": {
            "ready_all_events": "python -m scripts.seed_all_events_ready",
            "ready_force": "python -m scripts.seed_all_events_ready --force",
            "with_50_library": "python -m scripts.seed_all_events_ready --with-library",
            "real_only": "python -m scripts.seed_real_psd_pack",
            "library_only": "python -m scripts.seed_template_library",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed all event template packs ready for AGI (Traditional|Candid)"
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--with-library",
        action="store_true",
        help=f"Also generate+seed LIBRARY (~{TEMPLATES_PER_EVENT}/event multi-sheet)",
    )
    parser.add_argument(
        "--no-sample",
        action="store_true",
        help="Skip SAMPLE demo templates",
    )
    parser.add_argument(
        "--counts-only",
        action="store_true",
        help="Print counts table JSON without seeding DB",
    )
    args = parser.parse_args()

    if args.counts_only:
        catalog = build_all_events_catalog()
        print(json.dumps({"counts_table": _counts_table(catalog)}, indent=2))
        return

    result = asyncio.run(
        _run(
            force=args.force,
            with_library=args.with_library,
            with_sample=not args.no_sample,
        )
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
