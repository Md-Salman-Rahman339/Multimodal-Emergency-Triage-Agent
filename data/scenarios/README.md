# Synthetic Emergency Scenario Dataset (`data/scenarios/`)

All records are **synthetic academic simulation data**. No real patient names,
phone numbers, addresses, or recordings are present.

## Files

| File | Purpose |
|---|---|
| `text/dev.jsonl` | Training/development split (named `dev` to match `scripts/validate_data.py`) |
| `text/validation.jsonl` | Validation split |
| `text/test.jsonl` | Held-out test split (do not tune on it) |
| `splits.json` | Seed, counts, file SHA-256 hashes, per-split hashes and family lists |
| `REVIEW.md` | Human-review procedure and current review checklist |

## Generation

```powershell
$env:PYTHONPATH = "src"
python scripts/generate_scenarios.py
```

- Seed: `20261228`; count: 200; deterministic output.
- Categories: `road_accident`, `cardiac`, `breathing`, `injury`, `unconscious`,
  `minor`, `incomplete`.
- Language variants: `Bangla`, `Banglish`, `English`.
- Splits are grouped by `template_family`: a family never crosses splits, which
  prevents near-duplicate template leakage.
- Includes spelling variants, negation, uncertainty, contradictory statements,
  incomplete reports, and missing information.
- Gold labels follow `triage.core.models.PatientFields` and include the canonical
  `missing_fields` list.

## Record Schema

Each JSONL record contains `scenario_id`, `template_family`, `split`, `category`,
`language_variant`, `text`, `gold` (`location_text`, `location_node_id`,
`reported_symptoms`, `age_years`, `consciousness`, `breathing`, `missing_fields`),
`notes`, and `synthetic: true`.

## Validation

```powershell
$env:PYTHONPATH = "src"
python scripts/validate_data.py
```

## Limitations

- Synthetic template-driven text; it does not cover every Bangla regional idiom.
- Banglish spelling variants come from a fixed documented pool.
- Ambiguous/contradictory families intentionally preserve unknown/conflicting
  information and require human review before evaluation use.
