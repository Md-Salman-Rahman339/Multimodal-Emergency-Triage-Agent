# Synthetic Emergency Scenario Dataset Review Notes

- Generator seed: `20261228`
- Generator: `scripts/generate_scenarios.py`
- Synthetic only: yes (no real patient data, no PII patterns)
- Split policy: grouped by `template_family`; a family never crosses splits
- Training split is named `dev` (matches `scripts/validate_data.py`)

## Counts

| Category | dev | validation | test | Total |
|---|---:|---:|---:|---:|
| road_accident | 20 | 5 | 4 | 29 |
| cardiac | 16 | 4 | 4 | 24 |
| breathing | 16 | 4 | 4 | 24 |
| injury | 16 | 4 | 4 | 24 |
| unconscious | 28 | 4 | 4 | 36 |
| minor | 16 | 4 | 4 | 24 |
| incomplete | 26 | 5 | 8 | 39 |

## Language Variants

| Language | Count |
|---|---:|
| bangla | 67 |
| banglish | 67 |
| english | 66 |

## Review Procedure

1. Run the generator with the fixed seed and verify split hashes in `splits.json`.
2. Sample at least 20 records per split and check text/gold consistency (location, age, symptoms, consciousness, breathing, missing_fields).
3. Check that ambiguous, incomplete, negated, and contradictory families are represented and that template families do not cross splits.
4. Record reviewer name/date and any changes below before evaluation use.

## Review Status

- [ ] Second-member human review completed
- [ ] Gold labels verified against `docs/10_NLP_EXTRACTION.md`
- [ ] Split frozen (hash recorded in `data/scenarios/splits.json`)

Known limitations: scenarios are synthetic and template-driven; Banglish spelling variants are a fixed documented pool, not a full transliteration model; ambiguous and contradictory records intentionally include unknown/conflicting information.
