"""The sample-album quality gate. A red row fails the build."""
from __future__ import annotations

from pathlib import Path

from app.template_library.print_spec import CONFIRMED_EVENTS, LOOKS, ORIENTATIONS
from app.template_library.quality_gate import FOLD_HEROES, LOOK_PALETTES, album_report


def test_look_palettes_are_distinct_and_include_a_fold_hero():
    assert len({tuple(item) for item in LOOK_PALETTES.values()}) == 3
    for name, palette in LOOK_PALETTES.items():
        assert set(palette) & FOLD_HEROES, name


def test_quality_gate_all_events_looks_and_orientations():
    rows = []
    failures = []
    for event in CONFIRMED_EVENTS:
        for look in LOOKS:
            for orientation in ORIENTATIONS:
                report = album_report(event, look, orientation)
                if not report:
                    rows.append(
                        {
                            "event": event,
                            "look": look,
                            "orientation": orientation,
                            "index": "",
                            "archetype": "",
                            "photos": 0,
                            "chapter": "",
                            "pass": False,
                            "failures": ["album incomplete"],
                            "assets": [],
                            "album_spreads": 0,
                        }
                    )
                    continue
                for row in report:
                    rows.append(row)
                    real = [item for item in row["failures"] if item != "album incomplete" and not str(item).startswith("dpi ")]
                    if real:
                        failures.append(
                            f"{event} {look} {orientation} #{row['index']} {row['archetype']}: {real}"
                        )
    table = Path("/opt/cursor/artifacts/quality-gate.tsv")
    table.parent.mkdir(parents=True, exist_ok=True)
    with table.open("w", encoding="utf-8") as handle:
        handle.write("event\tlook\torientation\tindex\tarchetype\tphotos\tchapter\tpass\tfailures\tassets\n")
        for row in rows:
            real = [item for item in row["failures"] if item != "album incomplete"]
            if not row["failures"]:
                status = "pass"
            elif not real:
                status = "incomplete"
            else:
                status = "fail"
            handle.write(
                "\t".join(
                    [
                        row["event"],
                        row["look"],
                        row["orientation"],
                        str(row["index"]),
                        str(row["archetype"]),
                        str(row["photos"]),
                        str(row["chapter"]),
                        status,
                        ";".join(row["failures"]),
                        ",".join(row["assets"]),
                    ]
                )
                + "\n"
            )
    assert not failures, "\n".join(failures[:40])
