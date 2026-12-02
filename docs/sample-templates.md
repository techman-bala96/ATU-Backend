# SAMPLE templates (ready for AGI demos)

Seven event packs with `instruction_text` + `slot_brief` (`atu-slot-brief-v1`):

| Key | Event type | Stable template id |
|-----|------------|--------------------|
| `wedding` | Wedding / Muhurtham | `a1111111-1111-4111-8111-111111111101` |
| `reception` | Wedding Reception | `a1111111-1111-4111-8111-111111111102` |
| `engagement` | Engagement | `a1111111-1111-4111-8111-111111111103` |
| `baby_shower` | Baby Shower | `a1111111-1111-4111-8111-111111111104` |
| `valaikappu` | Valaikappu | `a1111111-1111-4111-8111-111111111105` |
| `birthday` | Birthday | `a1111111-1111-4111-8111-111111111106` |
| `corporate` | Corporate | `a1111111-1111-4111-8111-111111111107` |

## Load into ATU

```bash
# from ATU-Backend root
pip install -r requirements.txt
python -m scripts.seed_sample_templates
python -m scripts.seed_sample_templates --force   # replace sample ids
```

Each fixture folder under `fixtures/sample_templates/<key>/` contains:

- `blueprint.json` — canvas + slots with `instruction_text` / `slot_brief`
- `psd_layer_names.txt` — PSD layer naming to re-author a real PSD
- `meta.json` — event / style metadata

Placeholders are written under `storage/templates/...` (preview PNG + blueprint). Replace `template.psd.placeholder` with a real PSD using the layer names when available.

## Contract

Consumed by AGI-Backend sample album seed / `select_atu_template` (PR #3 role packs + slot_brief). See `docs/psd-slot-instruction-convention.md`.
