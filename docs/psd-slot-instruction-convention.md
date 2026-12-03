# PSD slot instruction convention (ATU → AGI)

**Version:** `atu-slot-brief-v1`  
**Product:** ATU template authoring + AGI auto-fill  
**Related:** CORE-03 / M2 pre-upload slot briefing

## Why

Industry album PSDs (Karizma / PiximFix / Delux / Smart Photo Selection / ProAlbum) usually mark photo placeholders as numbered **Frame / Photo** layers with clipping masks or smart objects. They rarely encode *who* or *what scene* belongs in each hole.

ATU authors put that briefing in the **layer name** (and optional `instr-*` child layers). On PSD upload, ATU extracts:

| Field | Purpose |
|-------|---------|
| `instruction_text` | Human-readable briefing (AGI `instructions.text`, slot UI) |
| `slot_brief` | Structured scene / roles / counts / pose / objects for matching |

## Slot detection

A layer is a photo slot when its name matches any of:

- `slot-*` (ATU canonical)
- `Frame N` / `Photo N` / `PBDTPL-N` (industry aliases → normalized to `slot-frame-NN`)
- **Shape frames** (real designer packs): `Rectangle N`, `Rectangle N copy M`, `Ellipse N`, `Rounded Rectangle N`, … with min side ≥ 200 px (vector/bbox geometry). These become slots **without inventing briefs** — `instruction_text` stays empty and `slot_brief.needs_briefing=true` until an author tags who/what.

Decorative groups (`Background`, `Ornaments`, `Text & Titles`, `[02] PHOTO FRAMES` buckets) are not slots by themselves. Tiny accent bars under labels are excluded by the min-side filter.

## Encoding briefing in the layer name

### Underscore tags (machine-friendly)

```
slot-reception-front-entrance__scene=entrance__roles=host+hostess+groom+bride__faces=2-4__pose=full_body__exclude=photographer__objects=decor+entrance
```

### Pipe tags (studio-friendly)

```
slot-muhurtham-thaali | scene:thaali | roles:groom,bride | faces:2 | Close-up of thaali tying
```

### Slug-only (chapter + scene inferred)

```
slot-reception-front-entrance
slot-reception-group-family
slot-birthday-stage-hero
```

`slot-<chapter>-<scene…>` → `chapter` + `scene_type` inferred from the slug.

### Instruction child layers

Inside a slot group (or clipped above the shape), layers named:

- `instr-*`
- `instruction-*`
- `note-*`
- `brief-*`

contribute free-text into `slot_brief.free_text` / `instruction_text`.

## Tag reference

| Tag keys | Values | Maps to |
|----------|--------|---------|
| `scene` | entrance, stage, cake, thaali, family_group, … | `slot_brief.scene_type` |
| `roles` / `include` | groom, bride, host, birthday_person, … (`+` or `,`) | `must_include_roles` |
| `exclude` | photographer, assistant, … | `must_exclude_roles` |
| `faces` / `count` | `2`, `2-4`, `5+` | `min_faces` / `max_faces` |
| `pose` | full_body, half_body, close_up | `pose_type` |
| `req` / `requirement` | required, optional | `requirement` |
| `shot` / `shot_type` | portrait, candid, ritual, detail | `shot_type` (`ritual` is a ritual moment) |
| `objects` / `obj` | decor, entrance, cake, stage, … | `required_objects` |
| `chapter` | reception, muhurtham, birthday, … | `chapter` (else from slug/group) |
| `note` / `text` | free prose | merged into free_text |

Role keys align with AGI event **role packs** (wedding, reception, birthday, corporate, …).

## API contract (ATU → AGI)

Each ATU `BlueprintSlot` returns:

```json
{
  "slot_name": "slot-reception-front-entrance",
  "instruction_text": "Reception — entrance; include host, hostess, groom, bride; 2-4 faces; full body; objects: decor, entrance.",
  "slot_brief": {
    "scene_type": "entrance",
    "chapter": "reception",
    "must_include_roles": ["host", "hostess", "groom", "bride"],
    "must_exclude_roles": ["photographer"],
    "min_faces": 2,
    "max_faces": 4,
    "pose_type": "full_body",
    "required_objects": ["decor", "entrance"],
    "raw_layer_name": "slot-reception-front-entrance__scene=entrance__…",
    "source": "layer_name"
  }
}
```

**AGI `select_atu_template` should map:**

```text
instructions.text              ← instruction_text
instructions.scene_type        ← slot_brief.scene_type
instructions.must_include_roles← slot_brief.must_include_roles
instructions.must_exclude_roles← slot_brief.must_exclude_roles
instructions.min_faces         ← slot_brief.min_faces
instructions.max_faces         ← slot_brief.max_faces
instructions.pose_type         ← slot_brief.pose_type
instructions.required_objects  ← slot_brief.required_objects
instructions.chapter           ← slot_brief.chapter
```

At the Faces/Slots wizard step, resolve role keys → registered identity IDs into `SlotRule.must_include` / `must_not_include`, and copy face/pose/object constraints onto the rule.

Backward compatible: older templates with only manual `instruction_text` still work (`slot_brief` may be null).

## Industry research (summary)

| Source | Convention | Gap vs ATU need |
|--------|------------|-----------------|
| PiximFix / Karizma packs | Groups `[01] Background`, `[02] Photo Frames`, numbered `Frame 01` | Geometry only |
| Delux Editor | PSD frame packs; mask auto-detect | No scene/role semantics |
| Smart Photo Selection | `Photo 01` fill order; clipping/smart object detect | Order, not who/what |
| ProAlbum-Designer | `$PBDTPL-` hole layers; separate instruction overlay for bleed | Print guides, not AI brief |
| Customer's Canvas | `<PH>` / `<FR>` markers in names | Placeholder markup, not roles |

ATU keeps industry detection aliases **and** adds rich briefing tags for AGI matching.

## Author checklist

1. Name every photo hole `slot-<chapter>-<scene>` (or `Frame N` + tags).
2. Add `__roles=` / `__faces=` / `__scene=` (or pipe form) for AI-critical slots.
3. Upload PSD in ATU; verify `instruction_text` + brief chips on template detail.
4. Optionally refine via PATCH `.../slots/{slot_name}/instruction`.
5. AGI album select-template imports briefing automatically.
