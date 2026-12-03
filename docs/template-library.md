# Template library — ≥50 multi-sheet albums per event

Gambit spreads (one PSD per page, 50 per event / look / orientation / size) are specified in [spread-print-spec.md](./spread-print-spec.md). This page is the older multi-sheet blueprint generator.

**Convention:** `atu-slot-brief-v1`  
**Generator:** `python -m scripts.generate_template_library`  
**Seed:** `python -m scripts.seed_template_library`

Indian printer-style album packs: multi-sheet books with **cover**, **flyleaf**, **transparent/acetate specialty**, **chapter openers**, content **spreads**, and **closing** sheets. Every slot carries human `instruction_text` plus structured `slot_brief` (roles, face counts, scene, chapter, sheet_kind).

## Counts (generated)

| Event key | ATU `event_type` | Role pack | Templates | Sheets (sum) | Slots (sum) |
|-----------|------------------|-----------|-----------|--------------|-------------|
| wedding | Wedding | wedding | 50 | 820 | ~1.9k |
| reception | Reception | reception | 50 | 820 | ~1.9k |
| engagement | Engagement | engagement | 50 | 820 | ~2.1k |
| baby_shower | Baby Shower | baby_shower | 50 | 820 | ~1.8k |
| valaikappu | Valaikappu | baby_shower | 50 | 820 | ~2.0k |
| birthday | Birthday | birthday | 50 | 820 | ~2.1k |
| corporate | Corporate | corporate | 50 | 820 | ~2.2k |
| maternity | Maternity | maternity | 50 | 820 | ~1.7k |
| retirement | Retirement | retirement | 50 | 820 | ~2.3k |
| upanayanam | Upanayanam | upanayanam | 50 | 820 | ~2.5k |
| housewarming | Housewarming | housewarming | 50 | 820 | ~2.0k |
| anniversary | Anniversary | anniversary | 50 | 820 | ~2.1k |
| annaprasanam | Annaprasanam | annaprasanam | 50 | 820 | ~2.5k |
| **Total** | | | **650** | **10 660** | **~27 k** |

Exact live totals: `fixtures/template_library/catalog.json`.

## Design notes (printer language)

- **Couple = 2** — couple / pair scenes set `min_faces=max_faces=2` with both principal roles.
- **Group counts** — family / guest / team scenes use ranges (e.g. 6–12, 4–14) and include role lists.
- **Specialty sheets** — flyleaf + transparent/acetate overlays per album; chapter openers for ritual sections (thaali, ring, bangle, keynote, …).
- **Styles × profiles** — 10 style families × 5 sheet-count profiles (10 / 12 / 16 / 20 / 24) → 50 templates/event.
- **Stable ids** — `uuid5(b2222222-…, atu-library:{event}:{index})` — does **not** collide with SAMPLE `a1111111-…1101–1107`.

## Blueprint shape

```json
{
  "template_id": "…",
  "event_type": "Wedding",
  "sheets": [
    {"sheet_index": 0, "sheet_kind": "cover", "title": "Cover", "slots": […]},
    {"sheet_index": 1, "sheet_kind": "flyleaf", "specialty": "flyleaf", "slots": […]},
    {"sheet_index": 3, "sheet_kind": "transparent", "specialty": "transparent", "slots": […]},
    {"sheet_index": 5, "sheet_kind": "chapter", "title": "Chapter — Muhurtham", "slots": […]}
  ],
  "slots": ["…flattened for AGI backward compat…"],
  "sheet_count": 12,
  "instruction_convention_version": "atu-slot-brief-v1"
}
```

Each slot `slot_brief` includes `sheet_index`, `sheet_kind`, `must_include_roles`, `min_faces` / `max_faces`, `scene_type`, `chapter`, `pose_type`, `required_objects`.

## Commands

```bash
# Materialize all blueprints under fixtures/template_library/<event>/
python -m scripts.generate_template_library --count 50

# Load into ATU DB + storage (auto-generates if event trees missing)
python -m scripts.seed_template_library
python -m scripts.seed_template_library --force --event wedding

# Examples (committed): fixtures/template_library/_examples/<event>/
```

## SAMPLE overlap

Seven SAMPLE demos (`scripts/seed_sample_templates`) keep fixed UUIDs for AGI `--from-atu`. This library is additive — separate id namespace and `LIBRARY —` titles.

## API

`GET /templates/{id}` returns `slots` plus `sheets` / `sheet_count` / `library_key` when the on-disk blueprint includes multi-sheet metadata.
