# Combined slots in the five Drive 15×28 sheets

The Photoshop binaries are not in the repository. Each fixture folder has `template.psd.placeholder`. What was measured:

- `blueprint.json` — every extracted shape-frame layer: name, z-order, bounding box, `mask_type: vector`, `overlaps_with`. `vector_path` and `mask_path` are null, so the knot list was not kept.
- `preview.png` — the flattened composite, 1200×642, scaled from 8400×4500. Gray is a filled shape. White is paper. The fold is x = 4200.

Annotated bounds (red boxes, blue fold) and page crops are in `docs/drive-compound/`.

## The rule the sheets actually use

| Relation | What was measured | How many photographs |
| --- | --- | --- |
| Flush union | Two boxes share a full edge, gap 0, and the fill is one connected region | One photograph. The shared edge is a seam. Faces stay off it. |
| Subtraction | A higher z-order box overlaps a larger lower box, and the preview shows the higher box covering that part of the lower fill | The larger box is one photograph whose visible mask is its rectangle minus the overlap. Each higher box is its own photograph. Faces of the large photograph stay in the remainder, not in the hole. |
| Near gap | Vertical or horizontal gap of about 12–48 px and a white line in the composite | Separate photographs. Touching is not a merge. |
| Mask smaller than the box | The layer box is a rectangle, but the gray fill does not use the whole box | The visible mask is the fill, not the box. On sheet 1_9 the right page is a stack of capsules. |

## Sheet by sheet

### 15×28-1_1 — one named slot, plus a fill the extractor did not name

Named slot `slot-rectangle-1`, z=0, box x=197 y=2530 w=3591 h=1773. The composite shows that box as a white-framed rectangle, fully gray, square corners.

A second gray component runs from about x=1113 to x=8393 and the full height, so it crosses the fold. No blueprint slot has that box. It is visible in `docs/drive-compound/15x28-1_1-left.png` as the large gray field behind and beside the framed rectangle. The framed rectangle is a separate photograph sitting on that field.

### 15×28-1_5 — separate frames, white gaps

Four named boxes. The three on the left (x=199, w=1689, h=942, y=1200 / 2166 / 3144) have vertical gaps of 24 px and 36 px. They are separate photographs. None of the four boxes overlap. The composite also has gray regions the extractor did not name: a full-height column from about x=1393 and a full-height right page from about x=4585. The named portrait sits on that right field.

### 15×28-1_6 — one photograph across the fold, and frames that overlap it

`slot-rectangle-4` is x=0 y=0 w=4200 h=2256. `slot-rectangle-4-copy` is x=4200 y=0 w=4200 h=2256. Gap between them is 0. They are the only flush pair that crosses the fold. The flattened gray is one component, x=0 to about 8393, y=0 to about 2250. That is one photograph cut by the fold, not two crops.

`slot-rectangle-5` and `slot-rectangle-5-copy` overlap `slot-rectangle-4` by 1374×189 px (the bottom of the band, the top of those frames). Their z-order is higher (3 and 4 against 1). In the composite the 2×2 grid is separate, with white gaps of 26–36 px, and the band stops at the top of the grid. The band's visible mask is its rectangle minus those overlaps.

The other frames (right stack, lower middle) are separate. Gaps are 26–33 px.

### 15×28-1_9 — overlaps on the left, capsules on the right

Left page. `slot-rectangle-4` (x=0 y=0 w=4200 h=1452) is overlapped by `slot-rectangle-1` (1762×511) and `slot-rectangle-2` (1460×513). `slot-rectangle-3` (x=0 y=2772 w=4200 h=1728) is overlapped by `slot-rectangle-1-2` (1761×501) and `slot-rectangle-2-copy-7` (1460×501). The higher frames are the inset photographs. The two full-width blocks are the photographs underneath, each with those insets cut out. The inset frames themselves are separate: gaps of 13–45 px, white strokes in `docs/drive-compound/15x28-1_9-left.png`.

Right page. The layer boxes are rectangles, but the fill is not. On the 1200-wide preview:

| Layer | Box | Gray inside the box | What the fill does |
| --- | --- | --- | --- |
| rectangle-2-copy-2 | 1102×717 | 0.60, left corners paper, mid-row gray starts 46% across | Fill is the right part of the box. Left end is empty. |
| rectangle-2-copy-4 | 1103×717 | 0.98, corners filled | Rectangle fill. |
| rectangle-2-copy-5 | 1744×717 | 0.83, left corners paper | Left end empty, body filled. |
| rectangle-2-copy-6 | 1102×717 | 0.17, center column is paper | Only a small gray piece at the right of the box. |
| rectangle-1-copy-3 | 3383×4500, z=9 | 0.83, left edge mostly paper | The tall layer behind the row. The capsules sit on top of it and cover most of it. |

`docs/drive-compound/15x28-1_9-right.png` shows the visible result: horizontal capsules with rounded left ends, staggered so each one starts further right or left than its neighbour, running off the right edge, with a white gap between them. Each capsule is its own photograph. Together they are one stepped group. They are not fused into one picture, because the paper gap is there.

### 15×28-1_10 — three frames cut into a panel

`slot-rectangle-2` is the left page, x=0 y=0 w=4200 h=4500, and it does not overlap anything.

`slot-rectangle-1` is x=6054 y=0 w=2346 h=4500, z=0. The three frames `copy-6`, `copy-5`, `copy-4` are x=4390, w=2239, h=1112, at y=867, 1989 and 3101, z=3, 2 and 1. Each overlaps the panel by 575×1112 px. `copy-4` and `copy-5` are flush (gap 0). `copy-5` and `copy-6` have a 10 px gap.

The composite (`docs/drive-compound/15x28-1_10-right.png`) shows the three frames as separate photographs with white rules, sitting across the gutter and into the gray panel. The panel remains visible above the top frame, below the bottom frame, and to the right of the frames. That remainder is one connected photograph. Its mask is the panel rectangle minus the three intersections.

## What the library stores

On each slot, AGIb carries `compound` when the slot is part of one of these:

```json
{"group_id": "union-1", "op": "union", "photo_mode": "one",
 "parts": [{"name": "left"}, {"name": "right"}],
 "seam": {"axis": "x", "at": 4200, "margin": 0.045}}
```

```json
{"group_id": "subtract-1-3", "op": "subtract", "photo_mode": "one",
 "cutouts": [[0.12, 0.40, 0.30, 0.55]]}
```

```json
{"group_id": "stepped-1", "op": "separate", "photo_mode": "per_part", "shape": "capsule"}
```

`photo_mode: one` means one crop for the whole combined shape. `per_part` means each piece has its own photograph. A paper gap (the near-gap rows above) stays `per_part`. A flush edge at the fold is `one`. An overlap in which this slot is the larger frame is `subtract`, and the smaller frame keeps its own photograph.

Placement uses that geometry. A union crop is one rectangle; `fold_hits_faces` rejects a face on the seam and the crop is slid sideways until the faces clear it. A subtract crop must keep the hair crown and the face box out of every cutout. A capsule mask is the stadium in `mask_path("capsule")`, and it is only offered for a single person, so a building or a decor still is not squeezed into a pill.

The 15×28 landscape previews for all 13 events and three looks are regenerated under `fixtures/spread_library/previews/`. The gate in `tests/test_placement_gate.py` checks those cells for a face and hair crown inside the visible mask, off the fold, and outside any cutout.
