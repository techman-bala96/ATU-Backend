# All events — templates ready (Traditional | Candid)

The Gambit library is the spread PSD catalog in [spread-print-spec.md](./spread-print-spec.md): 50 unique templates for each of 13 events × 3 looks × 2 orientations × 4 sizes. The five original Drive PSDs remain. Cloning those five geometries across events is not the library.

**Date:** 2026-12-02 (Asia/Calcutta)  
**Style family:** `traditional` \| `candid` (**Candid**, not Candy)  
**Task:** AAAP-31 — ready packs for every product event type

## Verdict

Every product event has a **ready** 15×28 @ 300 dpi / 16-bit pack:

| Layer | Per event | Notes |
|-------|-----------|-------|
| Real Drive geometries | **5 Candid + 5 Traditional** | Same 5 Rectangle layouts; `needs_briefing`; no invented who/what |
| LIBRARY generator | **~50** multi-sheet (when run) | Authored `slot_brief`; tagged `style_family` |

**Total ready from real geometries:** 13 events × 2 families × 5 sheets = **130** Gambits / **858** slots.

## Counts — event × style × size

| Event | Traditional 15×28 | Candid 15×28 | LIBRARY target |
|-------|------------------:|-------------:|---------------:|
| wedding | 5 (33 slots) | 5 (33 slots)* | 50 |
| reception | 5 | 5 | 50 |
| engagement | 5 | 5 | 50 |
| baby_shower | 5 | 5 | 50 |
| valaikappu | 5 | 5 | 50 |
| birthday | 5 | 5 | 50 |
| corporate | 5 | 5 | 50 |
| maternity | 5 | 5 | 50 |
| retirement | 5 | 5 | 50 |
| upanayanam | 5 | 5 | 50 |
| housewarming | 5 | 5 | 50 |
| anniversary | 5 | 5 | 50 |
| annaprasanam | 5 | 5 | 50 |

\*Wedding Candid keeps the original fixture UUIDs from the Drive ingest pack.

Machine-readable matrix: `fixtures/real_psd_pack/all_events_catalog.json`.

## How to seed (one command)

```bash
cd ATU-Backend

# Ready for AGI — all events, Traditional + Candid 15×28 (130 templates)
python -m scripts.seed_all_events_ready

# Force re-seed + include SAMPLE demos + LIBRARY ~50/event
python -m scripts.seed_all_events_ready --force --with-library

# Real pack only
python -m scripts.seed_real_psd_pack
python -m scripts.seed_real_psd_pack --event birthday --family candid
```

Filter example:

```
GET /templates/?event_type=birthday&style_family=candid&sheet_size=15x28&resolution_dpi=300&bit_depth=16
```

## Rules

- Real PSD Rectangle frames are source of truth for geometry.
- Do **not** invent role briefs — slots stay `needs_briefing` until PSD/editor content exists.
- Deprecated alias: upload `style_family=candy` normalizes to `candid`.
