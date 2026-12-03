"""Write spread PSDs into local object storage (not git).

Storage key: templates/spreads/{event}/{look}/{orientation}/{size}/{index}.psd
The default root is ./storage, the same tree the API serves under /storage.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.config import settings
from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS, SIZE_ORDER
from app.template_library.psd_writer import write_spread_psd
from app.template_library.spread_library import build_spread, catalog_summary, storage_key

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "spread_library"


def main() -> None:
    parser = argparse.ArgumentParser(description="Materialize spread PSDs into object storage")
    parser.add_argument("--event", action="append", default=[])
    parser.add_argument("--look", action="append", default=[])
    parser.add_argument("--orientation", action="append", default=[])
    parser.add_argument("--size", action="append", default=[])
    parser.add_argument("--limit", type=int, default=0, help="Stop after N files (0 = all selected)")
    args = parser.parse_args()
    events = tuple(args.event) or CONFIRMED_EVENTS
    looks = tuple(args.look) or LOOKS
    orientations = tuple(args.orientation) or ORIENTATIONS
    sizes = tuple(args.size) or SIZE_ORDER
    FIXTURES.mkdir(parents=True, exist_ok=True)
    (FIXTURES / "catalog.json").write_text(
        json.dumps(catalog_summary(), indent=2) + "\n",
        encoding="utf-8",
    )
    written = 0
    root = settings.storage_root
    for event in events:
        for look in looks:
            for orientation in orientations:
                for size in sizes:
                    for index in range(1, 51):
                        template = build_spread(event, look, orientation, size, index)
                        destination = root / storage_key(event, look, orientation, size, index)
                        write_spread_psd(template, destination)
                        written += 1
                        if written % 100 == 0:
                            print(f"wrote {written}", flush=True)
                        if args.limit and written >= args.limit:
                            print(f"stopped at {written}")
                            return
    manifest = {
        "storage_root": str(root),
        "prefix": "templates/spreads/",
        "files": written,
        "note": "PSD binaries live in object storage. They are not committed to git.",
    }
    (FIXTURES / "storage_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"done {written}")


if __name__ == "__main__":
    main()
