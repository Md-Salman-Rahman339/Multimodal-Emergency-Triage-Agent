# 07 - Database Design

## 1. Status and Scope

This is the **target schema** for the full system. SQLite is used locally; no
database file is committed. Implementation status (2026-12-24): `schema.sql`,
`db.py`, `repository.py` and `audit.py` are implemented in `src/triage/storage/` and
tested; `scripts/seed_db.py` loads synthetic graph/resource fixtures and optional
protocol provenance in one transaction. Stage 1 `visual-mvp/` uses CSV files only.
All data is synthetic.

- Engine: SQLite 3 via Python `sqlite3` (standard library).
- Location: `DB_PATH` environment variable (default `./data/triage.sqlite3`),
  gitignored.
- Conventions: `snake_case`; text UUIDs generated in Python (`uuid4`) for portable
  IDs; timestamps stored as ISO-8601 UTC text; JSON columns stored as TEXT validated
  by Pydantic before insert; booleans as INTEGER 0/1 with CHECK; foreign keys enabled
  with `PRAGMA foreign_keys = ON`.
- Migration approach: `schema.sql` creates tables idempotently with
  `CREATE TABLE IF NOT EXISTS`; a `schema_version` table tracks versions. No ORM
  required; parameterized SQL only.

## 2. Entity List

| Table | Purpose | Owner |
|---|---|---|
| `emergency_cases` | Case lifecycle record | Member 1 |
| `patient_information` | Extracted/corrected fields | Member 1/2 |
| `ambulances` | Simulated ambulance fleet | Member 4 |
| `hospitals` | Simulated hospitals | Member 4 |
| `hospital_facilities` | Simulated facility capabilities | Member 4 |
| `road_nodes` | Synthetic graph nodes | Member 4 |
| `road_edges` | Synthetic graph edges | Member 4 |
| `routes` | Computed route results | Member 1/4 |
| `recommendations` | Draft/final recommendation | Member 1/3 |
| `recommendation_hospitals` | Ranked hospital candidates | Member 1/4 |
| `protocol_documents` | Approved corpus metadata | Member 3 |
| `protocol_chunks` | Chunk metadata (vector in FAISS) | Member 3 |
| `recommendation_sources` | Citations used by a recommendation | Member 3 |
| `audit_logs` | Ordered audit events | Member 1 |
| `human_reviews` | Approve/reject records | Member 1 |

## 3. ER Diagram

```mermaid
erDiagram
    EMERGENCY_CASES {
        TEXT case_id PK
        TEXT input_type
        TEXT status
        TEXT raw_text
        TEXT audio_ref
        TEXT transcript
        TEXT transcript_edited
        TEXT created_at
        TEXT updated_at
    }
    PATIENT_INFORMATION {
        TEXT case_id PK,FK
        TEXT location_text
        TEXT location_node_id FK
        TEXT symptoms_json
        INTEGER age_years
        TEXT consciousness
        TEXT breathing
        TEXT missing_fields_json
        TEXT extraction_method
        REAL confidence
    }
    AMBULANCES {
        TEXT ambulance_id PK
        TEXT call_sign
        TEXT status
        TEXT node_id FK
        TEXT vehicle_type
        INTEGER crew_count
        REAL speed_kmph
    }
    HOSPITALS {
        TEXT hospital_id PK
        TEXT name
        TEXT node_id FK
        INTEGER ed_active
        INTEGER capacity
        INTEGER ed_beds_free
        TEXT status
        REAL latitude
        REAL longitude
    }
    HOSPITAL_FACILITIES {
        TEXT hospital_id PK,FK
        TEXT facility_name PK
        INTEGER available
    }
    ROAD_NODES {
        TEXT node_id PK
        TEXT name
        TEXT area
        REAL latitude
        REAL longitude
    }
    ROAD_EDGES {
        INTEGER edge_id PK
        TEXT source_node_id FK
        TEXT target_node_id FK
        REAL distance_km
        REAL travel_time_min
        INTEGER bidirectional
        TEXT street_name
    }
    ROUTES {
        TEXT route_id PK
        TEXT case_id FK
        TEXT algorithm
        TEXT origin_node_id FK
        TEXT destination_node_id FK
        TEXT path_nodes_json
        REAL cost_min
        REAL distance_km
        INTEGER explored_nodes
        REAL runtime_ms
        TEXT ambulance_id FK
    }
    RECOMMENDATIONS {
        TEXT recommendation_id PK
        TEXT case_id FK
        TEXT status
        TEXT summary
        TEXT reasons_json
        TEXT flags_json
        TEXT created_at
    }
    RECOMMENDATION_HOSPITALS {
        TEXT recommendation_id PK,FK
        TEXT hospital_id PK,FK
        INTEGER rank
        REAL estimated_cost_min
        INTEGER eligible
        TEXT reason
    }
    PROTOCOL_DOCUMENTS {
        TEXT doc_id PK
        TEXT title
        TEXT source_name
        TEXT source_url
        TEXT approval_status
        TEXT checksum
        TEXT added_at
    }
    PROTOCOL_CHUNKS {
        TEXT chunk_id PK
        TEXT doc_id FK
        INTEGER chunk_index
        TEXT text
        INTEGER token_count
        TEXT metadata_json
    }
    RECOMMENDATION_SOURCES {
        TEXT recommendation_id PK,FK
        TEXT chunk_id PK,FK
        REAL similarity_score
        INTEGER rank
    }
    AUDIT_LOGS {
        TEXT audit_id PK
        TEXT case_id FK
        INTEGER seq
        TEXT event_type
        TEXT actor
        TEXT payload_json
        TEXT correlation_id
        TEXT created_at
    }
    HUMAN_REVIEWS {
        TEXT review_id PK
        TEXT case_id FK
        TEXT decision
        TEXT reviewer
        TEXT notes
        TEXT decided_at
    }
    EMERGENCY_CASES ||--|| PATIENT_INFORMATION : has
    EMERGENCY_CASES ||--o{ ROUTES : has
    EMERGENCY_CASES ||--o{ RECOMMENDATIONS : produces
    EMERGENCY_CASES ||--o{ AUDIT_LOGS : records
    EMERGENCY_CASES ||--o{ HUMAN_REVIEWS : reviewed_by
    AMBULANCES ||--o{ ROUTES : assigned
    HOSPITALS ||--o{ HOSPITAL_FACILITIES : offers
    HOSPITALS ||--o{ RECOMMENDATION_HOSPITALS : candidate
    HOSPITALS ||--o{ RECOMMENDATIONS : winner_in
    ROAD_NODES ||--o{ ROAD_EDGES : source
    ROAD_NODES ||--o{ ROAD_EDGES : target
    PROTOCOL_DOCUMENTS ||--o{ PROTOCOL_CHUNKS : contains
    PROTOCOL_CHUNKS ||--o{ RECOMMENDATION_SOURCES : cited
    RECOMMENDATIONS ||--o{ RECOMMENDATION_SOURCES : cites
```

Note: `RECOMMENDATIONS` also has a nullable `selected_ambulance_id` and
`selected_hospital_id` (FK) not drawn to keep the diagram readable; add them in DDL.

## 4. Table Specifications

### 4.1 `emergency_cases`

| Column | Type | Constraints | Notes |
|---|---|---|---|
| `case_id` | TEXT | PK | UUID4 string |
| `input_type` | TEXT | NOT NULL CHECK IN ('text','audio') | |
| `status` | TEXT | NOT NULL CHECK IN ('received','processing','pending_review','approved','rejected','failed') | State machine |
| `raw_text` | TEXT | NULL | Original Bangla/Banglish text or edited transcript source |
| `audio_ref` | TEXT | NULL | Stored synthetic audio path/reference, not blob |
| `transcript` | TEXT | NULL | ASR output |
| `transcript_edited` | TEXT | NULL | Operator-corrected transcript |
| `asr_metadata_json` | TEXT | NULL | model, language, duration, runtime |
| `created_at` | TEXT | NOT NULL | UTC ISO-8601 |
| `updated_at` | TEXT | NOT NULL | UTC ISO-8601 |

Index: `idx_cases_status_created (status, created_at)`, `idx_cases_created (created_at)`.

### 4.2 `patient_information`

| Column | Type | Constraints |
|---|---|---|
| `case_id` | TEXT | PK, FK -> `emergency_cases(case_id)` ON DELETE CASCADE |
| `location_text` | TEXT | NULL |
| `location_node_id` | TEXT | NULL, FK -> `road_nodes(node_id)` |
| `symptoms_json` | TEXT | NOT NULL, JSON array (validated list[str]) |
| `age_years` | INTEGER | NULL CHECK (`age_years` IS NULL OR 0 <= `age_years` <= 120) |
| `consciousness` | TEXT | NOT NULL CHECK IN ('conscious','unconscious','unknown') |
| `breathing` | TEXT | NOT NULL CHECK IN ('normal','difficult','absent','unknown') |
| `missing_fields_json` | TEXT | NOT NULL, JSON array |
| `extraction_method` | TEXT | NOT NULL CHECK IN ('regex','llm','hybrid','operator') |
| `confidence` | REAL | NULL CHECK (NULL OR between 0 and 1) |
| `updated_at` | TEXT | NOT NULL |

Unknown values are stored as literal `unknown`/NULL/empty list, never guessed.
The implemented DDL allows `age_years = 0` to match the shared contract (OD-03,
pending team confirmation); the earlier sketch's strict `> 0` was inconsistent.

### 4.3 `ambulances`

| Column | Type | Constraints |
|---|---|---|
| `ambulance_id` | TEXT | PK |
| `call_sign` | TEXT | NOT NULL UNIQUE |
| `status` | TEXT | NOT NULL CHECK IN ('available','busy','offline','maintenance') |
| `node_id` | TEXT | NOT NULL, FK -> `road_nodes(node_id)` |
| `vehicle_type` | TEXT | NOT NULL CHECK IN ('basic','advanced','cardiac') |
| `crew_count` | INTEGER | NOT NULL CHECK >= 0 |
| `speed_kmph` | REAL | NOT NULL CHECK > 0 |
| `equipment_json` | TEXT | NOT NULL DEFAULT '[]' |
| `fuel_pct` | INTEGER | NOT NULL CHECK 0-100 |

Filtering condition for availability is explicit (at minimum `status='available'`).

### 4.4 `hospitals` and `hospital_facilities`

`hospitals`:

| Column | Type | Constraints |
|---|---|---|
| `hospital_id` | TEXT | PK |
| `name` | TEXT | NOT NULL |
| `node_id` | TEXT | NOT NULL UNIQUE, FK -> `road_nodes(node_id)` |
| `ed_active` | INTEGER | NOT NULL CHECK IN (0,1) |
| `capacity` | INTEGER | NOT NULL CHECK >= 0 |
| `ed_beds_free` | INTEGER | NOT NULL CHECK >= 0 AND <= capacity |
| `status` | TEXT | NOT NULL CHECK IN ('open','diversion','closed') |
| `latitude` | REAL | NULL |
| `longitude` | REAL | NULL |
| `notes` | TEXT | NULL |

`hospital_facilities`: composite PK `(hospital_id, facility_name)`; `facility_name`
TEXT; `available` INTEGER CHECK IN (0,1). Example facilities: `er_basic`,
`cardiac_care`, `trauma`, `pediatric`, `ventilator`, `imaging`.

### 4.5 `road_nodes` and `road_edges`

`road_nodes`: `node_id` PK, `name`, `area`, `latitude`, `longitude`.

`road_edges`: `edge_id` INTEGER PK AUTOINCREMENT, `source_node_id`, `target_node_id`
(both FK), `distance_km` > 0, `travel_time_min` > 0, `bidirectional` 0/1,
`street_name`; CHECK `source_node_id != target_node_id`; `UNIQUE(source_node_id,
target_node_id)`. Index on `source_node_id`.

Graph weights are `travel_time_min` for routing cost; `distance_km` is for display.
Bidirectional edges are expanded in code to both directions.

### 4.6 `routes`

| Column | Type | Constraints |
|---|---|---|
| `route_id` | TEXT | PK |
| `case_id` | TEXT | NOT NULL FK -> `emergency_cases` |
| `algorithm` | TEXT | NOT NULL CHECK IN ('astar','dijkstra') |
| `origin_node_id` | TEXT | NOT NULL FK -> `road_nodes` |
| `destination_node_id` | TEXT | NOT NULL FK -> `road_nodes` |
| `path_nodes_json` | TEXT | NOT NULL |
| `cost_min` | REAL | NULL (NULL iff no path) |
| `distance_km` | REAL | NULL |
| `explored_nodes` | INTEGER | NOT NULL |
| `runtime_ms` | REAL | NOT NULL |
| `ambulance_id` | TEXT | NULL FK -> `ambulances` |
| `found` | INTEGER | NOT NULL CHECK IN (0,1) |

### 4.7 `recommendations`, `recommendation_hospitals`, `recommendation_sources`

`recommendations`: `recommendation_id` PK, `case_id` FK, `status` CHECK IN
('draft','pending_review','approved','rejected'), `summary` TEXT, `selected_ambulance_id`
TEXT NULL FK, `selected_hospital_id` TEXT NULL FK, `reasons_json`, `flags_json`,
`model_info_json`, `created_at`, `updated_at`.

`recommendation_hospitals`: composite PK `(recommendation_id, hospital_id)`; `rank`
INTEGER; `estimated_cost_min` REAL NULL; `eligible` INTEGER; `reason` TEXT.
A hospital with `eligible=0` must have a non-empty `reason`.

`recommendation_sources`: composite PK `(recommendation_id, chunk_id)`;
`similarity_score` REAL; `rank` INTEGER; `cited_text` TEXT optional cached excerpt.

### 4.8 `protocol_documents` and `protocol_chunks`

`protocol_documents`: `doc_id` PK, `title`, `source_name`, `source_url` NULL,
`approval_status` CHECK IN ('approved','draft','rejected'), `checksum` TEXT,
`added_at`, `notes`.

`protocol_chunks`: `chunk_id` PK, `doc_id` FK, `chunk_index` INTEGER, `text` TEXT,
`token_count` INTEGER, `metadata_json` TEXT; UNIQUE `(doc_id, chunk_index)`.
FAISS vector IDs are aligned to a persisted `faiss_id`/row order stored in a
`chunk_vectors` mapping or the `chunk_id`-ordered index; rebuild must regenerate the
same ordering from a sorted `chunk_id` list.

### 4.9 `audit_logs`

| Column | Type | Constraints |
|---|---|---|
| `audit_id` | TEXT | PK |
| `case_id` | TEXT | NULL FK -> `emergency_cases` (NULL allowed for system events) |
| `seq` | INTEGER | NOT NULL, monotonically increasing per case |
| `event_type` | TEXT | NOT NULL (e.g. `case_received`, `asr_completed`, `fields_extracted`, `protocols_retrieved`, `route_computed`, `resources_filtered`, `safety_validated`, `recommendation_created`, `review_approved`, `review_rejected`, `error`) |
| `actor` | TEXT | NOT NULL (`system`, `operator:<id>`, `agent`) |
| `payload_json` | TEXT | NOT NULL DEFAULT '{}' |
| `correlation_id` | TEXT | NULL |
| `created_at` | TEXT | NOT NULL |

UNIQUE `(case_id, seq)` to preserve order; index on `case_id, seq`.

### 4.10 `human_reviews`

| Column | Type | Constraints |
|---|---|---|
| `review_id` | TEXT | PK |
| `case_id` | TEXT | NOT NULL FK -> `emergency_cases` |
| `decision` | TEXT | NOT NULL CHECK IN ('approved','rejected') |
| `reviewer` | TEXT | NOT NULL |
| `notes` | TEXT | NULL |
| `decided_at` | TEXT | NOT NULL |

A case in `pending_review` may receive a decision; the backend must reject duplicate
decisions for a closed case unless an explicit reopen flow is designed. The
implemented schema enforces at most one review per case with `UNIQUE(case_id)`
(OD-05, pending team confirmation) in addition to the transactional state guard.

## 5. State Transitions

```mermaid
stateDiagram-v2
    [*] --> received
    received --> processing
    processing --> pending_review: draft created
    processing --> failed: unrecoverable error
    pending_review --> approved: operator approves
    pending_review --> rejected: operator rejects
    approved --> [*]
    rejected --> [*]
    failed --> [*]
```

Only the backend service layer performs transitions; API handlers validate the
current status and emit audit events in the same transaction when possible.

## 6. DDL Sketch (Proposed)

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS emergency_cases (
    case_id TEXT PRIMARY KEY,
    input_type TEXT NOT NULL CHECK (input_type IN ('text','audio')),
    status TEXT NOT NULL CHECK (status IN
        ('received','processing','pending_review','approved','rejected','failed')),
    raw_text TEXT,
    audio_ref TEXT,
    transcript TEXT,
    transcript_edited TEXT,
    asr_metadata_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
-- Additional tables follow the specifications above.
```

### 4.11 Seed Inputs and Reset Semantics (Implemented, M1-04)

`scripts/seed_db.py` loads synthetic fixtures from `<data-dir>/graph/`:

- required CSVs: `nodes.csv`, `edges.csv`, `ambulances.csv`, `hospitals.csv`,
  `hospital_facilities.csv` with the columns in
  [08_DATASET_DESIGN.md](08_DATASET_DESIGN.md);
- optional `protocols/provenance.json` (list of entries, `documents` list, or
  `doc_id`-keyed object) for `protocol_documents` metadata;
- `ambulances.equipment` accepts a JSON string array or `;`/`|` separated values.

Default seeding is idempotent (upsert by primary/natural key) and all rows are
written in one `BEGIN IMMEDIATE` transaction; any parse, constraint, or FK failure
rolls the whole load back. `--reset` clears all data tables (child-first) inside the
same transaction before seeding; it is destructive. `--init-only` creates/applies
the schema without requiring fixtures. `--db-path` overrides `DB_PATH` from settings.
`protocol_chunks`, cases, recommendations, routes and audits are not created by
seed; they come from M3/M1 runtime code and operator flows.

The full schema lives in `src/triage/storage/schema.sql`. Repository and test
coverage for each table is completed in M1-05/M1-11.

## 7. Repository and Audit Implementation (M1-05)

Implemented concrete SQLite classes (each opens short-lived connections with foreign
keys and row factory enabled; writes use `BEGIN IMMEDIATE` transactions and only
parameterized value binding):

| Class | Implemented operations |
|---|---|
| `SQLiteCaseRepository` | `create`, `get`, `save_fields`, `save_transcript`, `update_transcript`, `set_status`, `list_recent` |
| `SQLiteAmbulanceRepository` | `list`, `get`, `upsert` |
| `SQLiteHospitalRepository` | `list`, `get`, `upsert` (facilities replaced atomically) |
| `SQLiteRouteRepository` | `save`, `get`, `list_for_case` |
| `SQLiteRecommendationRepository` | `save`, `get`, `list_for_case`, `get_latest_for_case`, `save_hospitals`, `list_hospitals`, `save_sources`, `list_sources` |
| `SQLiteProtocolRepository` | `upsert_document`, `get_document`, `list_documents`, `upsert_chunk`, `get_chunk`, `list_chunks` |
| `SQLiteReviewRepository` | `get_for_case`, `record_decision` |
| `SQLiteAuditRepository` | `append`, `list_for_case`, `list_events` |

Behavior and safety rules:

- `SQLiteCaseRepository.set_status` permits only non-review transitions
  (`received -> processing|failed`, `processing -> pending_review|failed`), rejects
  all other transitions, and rejects direct `approved`/`rejected` targets. Only
  `SQLiteReviewRepository.record_decision` can approve or reject.
- `record_decision` runs in one transaction: verifies a `pending_review` case, no
  existing review, and a latest recommendation in `pending_review`; inserts the
  review, updates case and recommendation status, and appends the required
  `review_approved` or `review_rejected` audit event. Concurrent decisions yield one
  winner and one conflict.
- `SQLiteAuditRepository.append` assigns the next per-case `seq` inside
  `BEGIN IMMEDIATE` (ignoring any caller-supplied `seq`), generates an ID when needed,
  and uses UTC timestamps. `list_for_case` orders by `seq`; `list_events` supports
  bounded limits and optional case/type filters.
- Terminal cases (`approved`, `rejected`, `failed`) cannot be edited through
  `save_fields`, `save_transcript` or `update_transcript`.
- Invalid foreign-key/constraint input is mapped to domain exceptions
  (`NotFoundError`, `ConflictError`, or `TriageValidationError`) where defined by the
  method; resources return Pydantic models (`AmbulanceInfo`, `HospitalInfo`) and
  storage records are typed dataclasses (`StoredRoute`, protocol/recommendation
  entries).
- The FastAPI layer (M1-07..M1-10) injects these repositories through
  `create_app`; API routes never issue raw SQL. Review routes call
  `SQLiteReviewRepository.record_decision` and expose audit/query responses from
  `SQLiteAuditRepository`.

## 8. Data Integrity Rules

1. Never store real patient data; synthetic scenarios only.
2. Unknown extraction values stay `NULL`, `'unknown'`, or `[]`; no defaults that look
   like findings.
3. Exclusion reasons are persisted for both ambulances and hospitals (JSON lists in
   recommendation or route records).
4. Audit rows are append-only in the application layer (no UPDATE/DELETE endpoints).
5. Parameterized queries only; no f-string SQL with user input.
6. Enable foreign keys on every connection; wrap multi-row writes in transactions.
7. Sensitive artifacts (`.sqlite3`, `.db`) are gitignored and never committed.

## 9. Test Checklist

- Schema applies cleanly to a temp DB twice (idempotent).
- Invalid enums/ages/capacity rejected.
- FK violations rejected.
- Seed script reproducible with same seed.
- Review state machine rejects invalid transitions.
- Audit sequence numbers are unique and ordered.
- Repository round-trips every Pydantic model.
- Parameterized queries verified by a payload containing quotes/semicolons.

M1-04 verification covers: schema applies cleanly twice, required tables and
`schema_version` exist, FK/CHECK constraints reject invalid cases/patients/resources/
edges/recommendations/routes/reviews, transaction commit/rollback, seed idempotence,
`--reset`, `--init-only`, clear missing/malformed fixture errors, and full rollback on
a fixture FK failure.

M1-05 verification covers: case/patient/resource/route/recommendation/protocol
repository round-trips and conflicts, terminal-case edit rejection, invalid status
transitions and review-only status protection, atomic approve/reject with audit
event, duplicate/concurrent review decisions (one winner), ordered per-case audit
sequences, atomic concurrent audit appends, filters/limits, missing-case rejection,
and duplicate audit ID rejection. API and full integration coverage remains
M1-11/M1-12.
