# 08 - Dataset Design

## 1. Principles

- **Synthetic only.** No real emergency calls, patient records, or real recordings.
- **Reproducible.** Generation uses fixed seeds; outputs are deterministic for the
  same configuration.
- **Labeled and reviewed.** Every scenario has gold fields and a category; a second
  member reviews a sample before the split is frozen.
- **Leakage-free splits.** Split by template family, not random rows, so near
  duplicates do not cross dev and test.
- **Separate provenance.** Audio is generated from text (e.g. TTS tool or synthetic
  recording) and a manifest records how each clip was made. Raw audio is gitignored;
  the manifest is tracked.

The repository currently has only placeholder READMEs in `data/scenarios/`,
`data/audio/`, `data/protocols/`, `data/graph/` and three CSVs in
`visual-mvp/data/`. No full-system dataset exists yet. `scripts/seed_db.py`
(M1-04) and `scripts/validate_data.py` (M1-06) are implemented and tested against
temporary synthetic fixtures; they are ready for the fixtures once delivered.

## 2. Target Scale (Proposal)

| Asset | Target | Notes |
|---|---:|---|
| Synthetic text scenarios | ~200 | Bangla, Banglish, spelling variants, regional expressions |
| Synthetic audio clips | 30-50 | Subset of text scenarios, clean + noisy conditions |
| Simulated ambulances | 5-10 | Available/busy/offline/maintenance statuses |
| Simulated hospitals | 3-5 | Open/diversion/closed, ED capacity, facilities |
| Road graph | ~30-60 nodes, ~50-120 edges | Connected synthetic city (e.g. Mirpur/Dhaka-inspired, not real data) |
| Protocol documents | 5-10 short docs | Approved synthetic/educational references |

These are targets, not generated counts. Report actual counts from the manifest.

## 3. Scenario Categories

| Category | Code | Example intended field patterns |
|---|---|---|
| Road accident | `road_accident` | injury, accident, bleeding, location, consciousness |
| Cardiac complaint | `cardiac` | chest pain, breathing difficulty, collapse |
| Breathing difficulty | `breathing` | asthma, shortness of breath |
| Other injury | `injury` | fall, fracture, burn, bleeding |
| Unconsciousness | `unconscious` | unconscious, not responding |
| Minor incident | `minor` | mild pain, small cut, stable |
| Unclear/incomplete | `incomplete` | missing location or vague description |

Each category targets roughly 20-35 scenarios; incomplete cases are intentionally at
least 15-20% of the set because missing-field handling is a core requirement.

## 4. Text Scenario Schema (JSONL)

One object per line in `data/scenarios/text/`:

```json
{
  "scenario_id": "txt-cardiac-0001",
  "template_family": "cardiac_chest_pain_family_a",
  "split": "dev",
  "category": "cardiac",
  "language_variant": "bangla",
  "text": "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।",
  "gold": {
    "location_text": "মিরপুর ১০",
    "location_node_id": "mirpur_10",
    "reported_symptoms": ["chest_pain"],
    "age_years": null,
    "consciousness": "unknown",
    "breathing": "unknown",
    "missing_fields": ["age_years", "consciousness", "breathing"]
  },
  "synthetic": true,
  "notes": "Fall is an event; consciousness not explicitly stated."
}
```

Rules:

- `gold` uses the same normalized vocabulary as the system: symptom codes
  (`chest_pain`, `breathing_difficulty`, `bleeding`, `fracture`, `burn`, `fever`,
  etc.) and enum values for consciousness/breathing.
- Never infer a value not supported by the text. If the text says "fell down" but
  not "unconscious", consciousness is `unknown`.
- `text` keeps original spelling; normalization is the system's job.
- `template_family` groups near-identical templates for split control.

### Variation Dimensions

- Script: Bangla Unicode, Banglish (Latin transliteration), mixed.
- Spelling variants: common Bangla misspellings, digit forms (১০ vs 10 vs ten),
  spacing/punctuation variance.
- Regional expressions: e.g. plausible informal Bangladeshi phrasing; keep
  respectful and non-clinical.
- Noise in text: filler words, hesitation, repetition, partial sentences.
- Completeness: location only, symptoms only, missing age/consciousness/breathing.

## 5. Audio Dataset Design

- **Source:** TTS or synthetic voice generation from selected text scenarios. Do not
  use real emergency calls.
- **Conditions:** clean and noisy (add synthetic noise such as cafe/street noise at
  fixed SNR levels, e.g. 15 dB and 5 dB) for a subset to support the clean-vs-noisy
  experiment.
- **Formats:** WAV mono 16 kHz for generation; allow MP3 upload tests separately.
- **Length:** 3-15 seconds per clip.
- **Manifest:** `data/audio/manifest.jsonl` tracked in Git:

```json
{
  "audio_id": "aud-cardiac-0001-clean",
  "scenario_id": "txt-cardiac-0001",
  "file": "aud-cardiac-0001-clean.wav",
  "condition": "clean",
  "duration_sec": 7.2,
  "sample_rate": 16000,
  "tts_engine": "name-and-version",
  "voice": "bn-female-1",
  "gold_transcript": "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।",
  "split": "dev",
  "synthetic": true
}
```

Audio files are gitignored by repository policy; the manifest and generation script
let anyone regenerate them locally. If generation tooling is not reproducible, record
exact parameters and limitations.

## 6. Resource Datasets

### 6.1 Ambulances (`data/graph/ambulances.csv`)

Columns: `ambulance_id, call_sign, status, node_id, vehicle_type, crew_count,
speed_kmph, equipment, fuel_pct`.

Include at least one available, one busy, one offline, and one maintenance unit so
filtering tests cover all statuses. `node_id` must exist in `road_nodes.csv`.

### 6.2 Hospitals (`data/graph/hospitals.csv`)

Columns: `hospital_id, name, node_id, ed_active, capacity, ed_beds_free, status,
latitude, longitude, notes`.

### 6.3 Hospital facilities (`data/graph/hospital_facilities.csv`)

Columns: `hospital_id, facility_name, available`.

Design at least one hospital excluded for each reason (ED inactive, no capacity,
missing required facility, unreachable) so eligibility tests are meaningful.

### 6.4 Road graph (`data/graph/nodes.csv`, `edges.csv`)

`nodes.csv`: `node_id, name, area, latitude, longitude`.

`edges.csv`: `source_node_id, target_node_id, distance_km, travel_time_min,
bidirectional, street_name`.

Requirements:

- Connected graph (all nodes reachable from all others ignoring direction, or
  documented one-way cases).
- Positive weights only.
- Travel time consistent with distance and plausible speed (e.g. 20-40 km/h urban).
- Include landmark nodes referenced by scenarios (location normalization map from
  text aliases to `node_id`).
- Coordinates are synthetic; if plotted on a map, label the layer as simulated.

## 7. Protocol Corpus

- Markdown documents in `data/protocols/`, e.g. `chest_pain_reference.md`,
  `breathing_difficulty_reference.md`, `road_accident_first_aid_reference.md`,
  `unconscious_patient_reference.md`, `burn_reference.md`,
  `general_emergency_workflow.md`.
- Content is approved educational/synthetic material written or compiled by the team
  from publicly usable sources, with a `provenance.json` entry per document:
  `doc_id, title, source_name, source_url, license_or_permission, approval_status,
  checksum, notes`.
- Do not copy copyrighted operational protocols without permission; when unsure,
  write original educational summaries and cite sources.
- Each document starts with title and scope; chunking preserves headings.

## 8. Splits and Held-Out Evaluation

- Generate ~70% dev, ~15% validation (optional), ~15% test; keep at least ~30 test
  scenarios across all categories.
- Split by `template_family` (and for audio, by `scenario_id`) so no family appears
  in both dev and test.
- Freeze `data/scenarios/splits.json` with scenario IDs and a SHA-256 checksum of the
  split file; record it in the evaluation report.
- Test labels are not edited after experiments begin. Any fix requires a documented
  re-freeze and re-run.
- Report actual counts per category/split in the data manifest.

## 9. Label Review Procedure

1. Generator creates scenarios and gold labels.
2. Owner samples at least 10 per category and checks against the rules in section 4.
3. A second member reviews a 20% sample independently; disagreements are resolved
   and the rule clarified in this document.
4. Record review date, reviewers, sample size, and agreement notes in
   `data/scenarios/REVIEW.md` (or manifest metadata).
5. Freeze split; only then run evaluation.

## 10. Data Validation Checklist

- All required keys present; IDs unique; enums valid.
- Every `location_node_id` exists in nodes; every resource `node_id` exists.
- Missing-field list matches null/unknown fields.
- No duplicate text within a split; no template family across splits.
- No real names, phone numbers, addresses of real people, or real recordings.
- Audio manifest files exist locally (audio content not committed).
- Protocol provenance complete with approval status.

## 11. Generation Script Contract

`scripts/generate_scenarios.py` should accept deterministic CLI arguments such as
`--seed`, `--count`, `--out-dir`, and write JSONL + manifest; it remains a TODO
placeholder owned by Member 2. `scripts/seed_db.py` is implemented (M1-04): it loads
the graph/resource CSVs above and optional `data/protocols/provenance.json` into
SQLite within one transaction, upserts idempotently, supports `--reset` and
`--init-only`, and parses `ambulances.equipment` as a JSON string array or `;`/`|`
separated tokens. `scripts/validate_data.py` is implemented (M1-06) and validates
all of the checks in section 10 before seeding or evaluation. Full-system fixture
files are still not present in the repository.

## 12. Validation Script Usage (Implemented, M1-06)

Run the validator from the repository root after installing the package (or set
`PYTHONPATH=src`):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\validate_data.py --data-dir data
```

Equivalent long-form command after an editable install:

```powershell
python scripts/validate_data.py --data-dir data
```

Output and exit behavior:

- Exit `0` and print per-asset counts when there are no errors.
- Exit `1`, print every `error: <file>:<line>: <reason>` to stderr, and print a
  summary when validation fails.
- Warnings (for example a missing `scenarios/splits.json`, a non-SHA-256 checksum,
  or no protocol marked `approved`) go to stderr but do not fail validation unless
  they are listed as errors.
- PII-like values are never echoed back in error messages; only the pattern type
  and field name are reported.

What is checked:

1. **Scenarios (`scenarios/text/*.jsonl`)**
   - valid JSON object per line; required keys and non-empty fields
   - `synthetic` is strictly `true`; valid `category`, `split`, `template_family`
   - unique `scenario_id`; no duplicate scenario text within a split or across
     splits; no `template_family` appearing in more than one split
   - `gold` required keys/types: `location_text`, `location_node_id` (must exist in
     `graph/nodes.csv`), `reported_symptoms` (list of non-empty strings),
     `age_years` (`0..120` or `null`), consciousness/breathing vocabulary, and
     `missing_fields` matching values derived from null/unknown/empty rules
2. **Road graph (`graph/nodes.csv`, `graph/edges.csv`)**
   - required columns, unique node IDs, finite coordinates in valid ranges
   - non-empty names/areas; positive finite distance and travel time; valid
     bidirectional flag; no self-loops or duplicate directed edges; existing
     source/target nodes
   - implied travel speed (`distance_km / (travel_time_min / 60)`) must be within
     `1..120 km/h` (broad sanity bound; docs recommend roughly 20-40 km/h urban)
   - the graph must be connected ignoring edge direction; unreachable nodes are
     reported
3. **Ambulances (`graph/ambulances.csv`)**
   - required columns; unique `ambulance_id` and `call_sign`; valid status and
     vehicle type; existing node; non-negative crew; positive speed; fuel
     percentage `0..100`; equipment as JSON list or `;`/`|` separated tokens
   - all four statuses (`available`, `busy`, `offline`, `maintenance`) must appear
     at least once
4. **Hospitals and facilities (`graph/hospitals.csv`,
   `graph/hospital_facilities.csv`)**
   - unique hospital IDs and node IDs; existing hospital node; boolean ED active;
     non-negative capacity; `0 <= ed_beds_free <= capacity`; valid hospital status;
     optional coordinates in range
   - unique `(hospital_id, facility_name)` rows, existing hospital, boolean
     available flag
5. **Protocols (`protocols/provenance.json` + `protocols/*.md`)**
   - provenance may be a list, `{ "documents": [...] }`, a `doc_id`-keyed object,
     or a single document object
   - required fields: `doc_id`, `title`, `source_name`, `license_or_permission`,
     `approval_status` (`approved`/`draft`/`rejected`), `checksum`; optional
     valid `http(s)` `source_url`, `notes`
   - each entry maps to a Markdown document via optional `file`/`filename` or
     `<doc_id>.md`; every Markdown file (excluding `README.md`) needs provenance
   - if checksum is a 64-character SHA-256 digest (optional `sha256:` prefix), the
     file hash must match; other checksum formats produce a warning
6. **Prohibited real personal information patterns**
   - scans scenario text, gold location text, protocol documents/provenance text
     and resource names/notes for Bangladeshi phone-like numbers, email addresses,
     and long 10/13/17-digit identification-number-like values
   - this is a heuristic pattern check, not a substitute for human review of
     synthetic-only provenance; real recordings and real patient data remain
     prohibited
7. **Current repository state**
   - `data/graph/`, `data/scenarios/text/`, and `data/protocols/provenance.json`
     are not present yet, so running the command now exits `1` with clear
     `missing required file` errors. This is expected until Members 2, 3 and 4
     deliver fixtures; do not bypass validation in CI or evaluation.
