# Drive 15×28 sheet analysis

The five real sheets live in `fixtures/real_psd_pack/` as `15x28-1_1`, `15x28-1_5`, `15x28-1_6`, `15x28-1_9` and `15x28-1_10`. Each blueprint was read from the PSD. The canvas is **8400×4500 px**, 300 dpi, 16-bit RGB. That is one spread: two pages of 14 inches, 15 inches tall. The fold is the vertical line at **x = 4200**.

The Photoshop files name their photo holes `Rectangle`, `Rectangle 1 copy`, and so on. The extractor kept every shape frame whose shorter side is at least 200 px. Masks are vector. Several frames share a z-order and an `overlaps_with` list, so a small frame sits on top of a full-page frame.

## What each sheet actually does

| Sheet | Slots | How the spread is built |
| --- | --- | --- |
| 1_1 | 1 | One landscape frame on the lower left page (`x=197`, `w=3591`, so it ends at 3788, short of the fold). The rest of the spread is negative space. |
| 1_5 | 4 | Left page: three equal landscape frames stacked (`x=199`, `w=1689`). Right page: one portrait frame. Nothing crosses x=4200. |
| 1_6 | 9 | Left page opens with a full-bleed half (`x=0`, `w=4200`, `h=2256`). The right page opens with the matching half (`x=4200`, `w=4200`). Smaller frames overlap the left bleed. The two halves meet exactly on the fold but are stored as two layers, not one path. |
| 1_9 | 14 | Left page is two large blocks with a column of insets overlapping them. The right page is a tall bleed (`x=5017`, `w=3383`, full height) with a grid of small frames on top of it. The tall bleed starts after the fold, so it does not cross it. |
| 1_10 | 5 | Left page is one full-bleed half (`x=0`, `w=4200`, full height). Right page is another full-bleed (`x=6054` to the edge) with three stacked frames overlapping it. Those three start at `x=4390`, just past the fold. |

## Rules taken from these sheets

- A spread is two pages. Most photographs stay entirely on the left page or entirely on the right page.
- When a photograph is meant to run across the fold, it is one continuous picture. Sheet 1_6 stores that as two layers that meet at x=4200. Measured on the flattened preview, those two layers are one connected gray region from x=0 to about x=8393, y=0 to about y=2250. The library stores that as one slot with `compound.op = union`, `photo_mode = one`, a left part and a right part, and `fold_ratio` in the AGIb block. The crop is one rectangle. No face may sit on the fold (a band of 4.5% of the crop width on either side of `fold_ratio`).
- Where a higher frame overlaps a lower frame, the lower photograph is the rectangle minus the overlap. Sheet 1_10 is the measured example. See `docs/compound-slots.md`.
- The Photoshop files are not in this repository (each fixture has `template.psd.placeholder`). Layer bounds, z-order and `overlaps_with` come from the extracted blueprints. Visible shape comes from the flattened `preview.png` of each sheet. Vector knot lists were not stored (`vector_path` is null).
- Full-bleed halves and overlapping insets are part of the design. A slot may overlap another; the higher z-order wins. The blueprint field `overlaps_with` records that.
- Vector masks are the visible hole. The bounding box is only the frame the mask is drawn in. Placement has to keep the head, including hair, inside the mask, not merely inside the box.
- Negative space is deliberate (sheet 1_1). It is not an empty grid cell in the middle of a page of identical rectangles.
- There is no separate “Traditional” pack in this Drive folder. The five files were filed as candid. Traditional, candid, and traditional + candid in the library are three different drawings, not one drawing with a different border colour.

## AGIb fields added for this

`mask.shape`, `mask.path`, `chapter`, `chapter_label`, `content_type`, `crosses_gutter`, `fold_ratio`, `category`, `preview_photo`.
