# Spread print spec

Album Generation Intelligence Gambits are one layered PSD per spread.

## Print path

| Field | Value |
| --- | --- |
| Resolution | 300 dpi |
| Depth | 16-bit per channel |
| Color | RGB |
| ICC | Adobe RGB (1998) primaries and gamma 2.19921875, written into the PSD. This is a print-path profile, not Adobe's redistributable binary. |
| Slots | Empty placeholders. Sample photographs are previews only. |

The label is `{short}x{long}` in inches. Landscape pixels are long × short. Portrait swaps the axes. These are trim canvases, the same rule as the Drive file labeled `15x28`, which is 8400×4500 px (28 in × 15 in).

| Size | Landscape px | Portrait px | Inches |
| --- | --- | --- | --- |
| 12x24 | 7200×3600 | 3600×7200 | 24 × 12 |
| 12x30 | 9000×3600 | 3600×9000 | 30 × 12 |
| 12x36 | 10800×3600 | 3600×10800 | 36 × 12 |
| 15x28 | 8400×4500 | 4500×8400 | 28 × 15 |

`12x36` gains an extra column or row because it is much wider (or, in portrait, much taller) than `15x28`. The other sizes are not uniform scales of one drawing.

## Matrix

13 events × 3 looks (Traditional, Candid, Traditional + Candid) × 2 orientations × 4 sizes × 50 spreads = **15,600** library templates.

The five original Drive PSDs stay in the catalog as wedding / candid / landscape / 15×28. They are not duplicated across events.

## Slot content inside the PSD

Each photo layer name carries `roles`, `faces` (min-max), `req` (`required` or `optional`), and `shot` (`portrait`, `candid`, `ritual`, `detail`). The same JSON is stored in the layer's `AGIb` metadata block. Ingest reads that block first.

## Where the files are

`storage/templates/spreads/{event}/{look}/{orientation}/{size}/{nn}.psd`

That `templates/` prefix is this service's object storage. The binaries are gitignored. `fixtures/spread_library/catalog.json` is the count matrix.

```bash
python -m scripts.materialize_spread_library
```

## Gambit API

Filter orientation, then size, then 300 dpi and 16-bit, plus event and look:

```
GET /api/v1/templates/catalog
GET /api/v1/templates/?orientation=portrait&sheet_size=15x28&resolution_dpi=300&bit_depth=16&event_type=wedding&style_family=traditional_candid
GET /api/v1/templates/{id}
GET /api/v1/templates/{id}/filled-preview
```

`style_family=both` and `Traditional + Candid` normalize to `traditional_candid`. `candy` still normalizes to `candid`.
