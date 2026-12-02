# Gambit catalog model (album sheets)

**Date:** 2026-12-02  
**Product:** ATU album template catalog

## Album = many Gambits

An **album** is a collection of **Gambit** templates (spreads / sheets). Each Gambit has **slots** (photo holes). Slot **content** (who / what) must come from the PSD layer info — ATU must not invent role briefs when the designer left frames unnamed.

| Term | Meaning |
|------|---------|
| Album | Ordered set of Gambit sheets for an event |
| Gambit | One sheet/spread template (often one PSD) |
| Slot | Photo placeholder with geometry (+ optional `slot_brief`) |

## Catalog UX filters (after event type)

Photographers pick filters in this order:

1. **Event type** — wedding, reception, engagement, …
2. **Style family** — `traditional` \| `candid` (two album looks; **Candid**, not “Candy”)
3. **Sheet size** — e.g. `15x28`, `12x36`, …
4. **Resolution** — `resolution_dpi` (e.g. `300`)
5. **Color bit depth** — `bit_depth` (e.g. `8` / `16`) plus optional `color_mode` (`RGB`)

Expect ~50 Gambits per size class as packs grow; multiple size/dpi/bit variants.

### List API query params

`GET /templates/`

| Param | Example | Notes |
|-------|---------|-------|
| `event_type` | `wedding` | First filter |
| `style_family` | `candid` | `traditional` or `candid` |
| `sheet_size` | `15x28` | Print size label |
| `resolution_dpi` | `300` | Integer |
| `bit_depth` | `16` | Integer |
| `color_mode` | `RGB` | Optional |
| `orientation` / `style_type` | … | Legacy / freeform still supported |

Example:

```
GET /templates/?event_type=wedding&style_family=candid&sheet_size=15x28&resolution_dpi=300&bit_depth=16
```

Upload form fields: same catalog keys (`style_family`, `resolution_dpi`, `color_mode`, `bit_depth`) plus existing `event_type` / `orientation` / `sheet_size` / `style_type`. DPI / color / bit are also read from the PSD header when omitted.

## Drive 15×28 Candid pack (seeded)

Source: Google Drive zip `1M4eRodU9O0UmbvwVf6iL-uVmX2ZWOy-i` → `15X28/` (5 PSDs).

| Field | Value |
|-------|--------|
| `style_family` | **candid** (folder had no Traditional/Candid label — product default) |
| `sheet_size` | `15x28` |
| `resolution_dpi` | `300` |
| `color_mode` | `RGB` |
| `bit_depth` | `16` |
| Canvas | `8400×4500` px |
| Templates | **5** Gambits |
| Slots | **33** total (1+4+9+14+5) — all `needs_briefing` |

Seed:

```bash
python -m scripts.seed_real_psd_pack
python -m scripts.seed_real_psd_pack --force
# optional live parse from extracted zip:
python -m scripts.seed_real_psd_pack --from-psd-dir /path/to/15X28 --force
```

Fixtures live under `fixtures/real_psd_pack/` (blueprints + previews; not the 1.4 GB originals).

`Traditional` is supported via the same `style_family` filter field (cloned for all events in the all-events seed). Deprecated alias: `candy` → `candid`.

See [all-events-templates-ready.md](./all-events-templates-ready.md).

## Related

- [psd-slot-instruction-convention.md](./psd-slot-instruction-convention.md) — authored `slot-*` briefs
- [sample-templates.md](./sample-templates.md) / [template-library.md](./template-library.md) — generated SAMPLE/LIBRARY demos
