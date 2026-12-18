# Synthetic Data and Database Design

This is a proposed SQLite design, not an existing schema. Use synthetic records only. Do not check in `.sqlite`/`.db` files, audio, generated vector indexes, model artifacts, or real personal/health information. `data/audio/` is Git-ignored except its `.gitkeep` marker.

## Proposed Entities

Use stable text UUIDs (or integer surrogate keys consistently) and UTC ISO-8601 timestamps. Apply SQLite `NOT NULL`, `CHECK`, `UNIQUE`, and foreign-key constraints; enable foreign keys on each connection. Store booleans as integer `0/1`, enums as constrained text, and structured field values as normalized columns or JSON only when schema evolution justifies it. Never store raw audio/transcripts longer than the academic workflow needs; define a retention policy before implementation.

| Table | Primary key / foreign keys | Proposed fields and constraints |
|---|---|---|
| `emergency_cases` | `case_id` PK | `created_at` NOT NULL; `input_kind` CHECK text/audio; `status` CHECK pending/review/approved/rejected/failed; `synthetic` CHECK = 1; optional transcript reference; no real person identifiers |
| `patient_information` | `case_id` PK/FK to cases | `location` nullable; `age_years` nullable CHECK 0..120; `reported_symptoms_json` NOT NULL; `consciousness` nullable constrained enum; `breathing_status` nullable constrained enum; `missing_fields_json` NOT NULL |
| `ambulances` | `ambulance_id` PK | `node_id` FK; `availability_status` constrained enum; `synthetic` CHECK = 1 |
| `hospitals` | `hospital_id` PK | `node_id` FK; `name` synthetic label; `ed_active` boolean; `capacity` integer CHECK >=0; `synthetic` CHECK = 1 |
| `hospital_facilities` | composite PK (`hospital_id`,`facility_code`) | hospital FK; facility code; optional availability boolean; synthetic only |
| `road_nodes` | `node_id` PK | `label`; optional synthetic coordinates; coordinate system documented; no live GPS |
| `road_edges` | `edge_id` PK | `from_node_id`,`to_node_id` FKs; `travel_time_seconds` REAL CHECK >=0; `direction`/edge identity; optional synthetic closed flag |
| `routes` | `route_id` PK; `case_id`, optional `ambulance_id` and `hospital_id` FKs | `algorithm` CHECK astar/dijkstra; `node_path_json`; `cost_seconds` nullable CHECK >=0; `explored_nodes` >=0; `found` boolean; graph version; CHECK at most one resource FK is populated |
| `recommendations` | `recommendation_id` PK; `case_id` FK | `created_at`; structured payload JSON; `state` pending/approved/rejected; explanation and source IDs; never imply clinical validation |
| `protocol_documents` | `document_id` PK | `title`, `source_uri`, `version`, `approved_for_demo` boolean, `content_hash`; retain source metadata, not necessarily corpus text in DB |
| `audit_logs` | `audit_id` PK; `case_id` FK | `timestamp`, `actor_type`, `event_type`, `correlation_id`, minimal redacted `details_json`; append-only by application policy |
| `human_reviews` | `review_id` PK; `case_id` FK; recommendation FK | `reviewer_label` synthetic/anonymized, `decision` approve/reject/request-info, `reason_code`, `created_at`; reviewer identity policy TBD |

Relations: one case has zero/one patient-information record, many routes, recommendations, audit events, and reviews. Each hospital has many facility rows. Each route references a road graph version and optionally one resource. Protocol documents can support many recommendations; if normalized citation rows are needed, add `recommendation_sources(recommendation_id, document_id, chunk_id)` with composite key. Ambulances/hospitals each occupy a road node; a node can hold multiple resources.

## Synthetic Dataset Plan

Target only after generation code exists: about 200 synthetic text cases; 30–50 synthetic Bangla/Banglish audio samples; 5–10 simulated ambulances; 3–5 simulated hospitals; a small weighted road graph; and clearly labeled synthetic/educational protocol documents with provenance. Current data directories contain README placeholders, not these corpora.

Scenario categories: road accidents, cardiac-related complaints, breathing difficulty, injuries, unconsciousness, minor incidents, and unclear/incomplete reports. Include Bangla and Banglish, spelling variation, regional phrasing, missing fields, controlled noise, and benign ambiguous cases. Do not use real calls or copied personal stories. Audio generation/consent provenance is TBD; if recording volunteers is considered, obtain institutional/consent review and do not proceed with identifiable health stories.

Suggested JSONL case shape:

```json
{"case_id":"synthetic-0001","text":"synthetic Bangla description","expected":{"location":null,"age_years":null,"reported_symptoms":[],"consciousness":null,"breathing_status":null},"scenario_category":"unclear","split":"development","seed":42}
```

Every case needs provenance (`synthetic generator/version`), schema version, stable ID, category, expected labels, and generation seed. Validate with Pydantic/JSON Schema, check duplicates and label consistency, and review for accidental personal data. Split by scenario/template family before paraphrase augmentation to prevent near-duplicate leakage. Keep a held-out evaluation split unavailable to prompt/rule tuning. Report counts and exclusions from actual generated files only.

Audio manifest fields should include sample ID, synthetic source/generation note, reference transcript, language variety, noise condition, duration, and split; audio content remains local/ignored. Road fixtures should version nodes, directed edges, nonnegative weights in seconds, resource placements, and a deterministic seed. Protocol metadata should include source, version/date, approval status for the demo, chunk offsets, and content hash. FAISS vectors are rebuildable artifacts; metadata and citations are stored separately and index/model versions must be recorded.

## Reproducibility and Data Safety

Pin model IDs/settings and document download/cache behavior. Use fixed seeds for generated graphs/scenarios where supported. Never report dataset size or evaluation scores until checked from actual artifacts. Raw model outputs and transcripts are not automatically safe to retain; define minimal logging and retention. Current `.gitignore` and `scripts/check_sensitive_files.py` block common secret/audio/database/model/index artifacts; follow those controls and inspect staged files before commit.