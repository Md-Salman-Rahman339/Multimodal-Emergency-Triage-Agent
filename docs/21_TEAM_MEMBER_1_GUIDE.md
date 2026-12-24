# 21 - Team Member 1 Guide

## Role: System Architecture, Backend, Database and Data Engineering

**Name:** Md.Salman Rohoman Nayeem  
**Estimated effort:** 90-112 person-hours  
**Primary ownership:** `src/triage/api/`, `src/triage/storage/`, `src/triage/config/`,
`src/triage/core/` (shared), synthetic data validation and seeding.

## 1. Responsibilities

1. Inspect and finalize overall system architecture, folder structure and component
   interactions.
2. Maintain architecture diagrams, DFD, sequence and ERD docs.
3. Define shared Pydantic contracts in `core/`: case, patient fields, resources,
   routes, recommendation, review, audit, errors.
4. Design SQLite schema, constraints, indexes and state transitions.
5. Implement FastAPI app factory, routers, dependency injection, error envelope.
6. Implement repositories, CRUD operations and audit log storage.
7. Implement synthetic dataset management/validation and seed scripts.
8. Prepare API documentation and integration contracts.
9. Write backend and contract tests; support integration tests.
10. Coordinate contract change reviews and release preparation.

## 2. Learning Prerequisites (in order)

1. Python modules, packages, classes, functions, exceptions, type hints, context
   managers, `dataclasses`, `typing` - https://docs.python.org/3/tutorial/
2. Git branching/commits/PRs - https://git-scm.com/doc
3. HTTP/REST basics (methods, status codes, headers, JSON).
4. Pydantic v2 models, validation, settings - https://docs.pydantic.dev/latest/
5. FastAPI tutorial: path/query/body params, dependencies, errors, testing -
   https://fastapi.tiangolo.com/tutorial/
6. SQLite/SQL: schema, keys, constraints, transactions, indexes -
   https://www.sqlite.org/docs.html
7. pytest basics - https://docs.pytest.org/en/stable/
8. Mermaid syntax for diagrams.

Study architecture and contracts before writing endpoints. Learn Pydantic before
FastAPI because FastAPI uses it directly.

## 3. Technologies You Own

Python 3.11, FastAPI, Uvicorn, Pydantic v2, pydantic-settings, HTTPX (tests),
SQLite (`sqlite3`), Pandas (validation scripts), pytest, Mermaid.

## 4. Expected Files

```text
src/triage/core/
    __init__.py
    enums.py
    models.py
    exceptions.py
src/triage/config/
    settings.py
src/triage/storage/
    schema.sql
    db.py
    repository.py
    audit.py
src/triage/api/
    main.py
    deps.py
    errors.py
    schemas.py
    routes/emergency.py
    routes/resources.py
    routes/reviews.py
    routes/audit.py
    routes/evaluation.py
scripts/
    seed_db.py
    validate_data.py
tests/
    api/test_emergency_api.py
    api/test_review_api.py
    api/test_audit_api.py
    unit/test_contracts.py
    unit/test_storage.py
    fixtures/ (shared synthetic)
docs/
    07_DATABASE_DESIGN.md
    15_BACKEND_API_DESIGN.md
    03_SYSTEM_ARCHITECTURE.md (co-maintainer)
```

## 5. Input/Output Contracts

- **Inputs from M2:** `PatientFields` semantics (null/unknown rules), `TranscriptResult`.
- **Inputs from M3:** `RecommendationDraft`, `SafetyResult`, tool result schemas.
- **Inputs from M4:** `RouteResult`, `AmbulanceRecommendation`,
  `HospitalRecommendation`.
- **Outputs to all:** `CaseRecord`, repositories, audit events, API responses,
  configuration settings.

Contract definitions live in [INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md); you
maintain the actual models and require two reviews for changes.

## 6. Implementation Steps

### Step 1 - Contracts

1. Create `core/enums.py` (case status, input type, consciousness, breathing,
   extraction method, review decision, algorithm).
2. Create `core/models.py`: `CaseRecord`, `PatientFields`, `RetrievedChunk`,
   `RouteResult`, `AmbulanceInfo`, `HospitalInfo`, `Recommendation`,
   `SafetyResult`, `AuditEvent`, `ReviewDecision`, `ExcludedResource`.
3. Configure `extra="forbid"`, strict nullability, validators for age 0-120,
   confidence 0-1, non-empty ids.
4. Add unit tests: serialization round-trip, invalid values rejected, null
   preservation, unknown enums.

### Step 2 - Configuration

1. `config/settings.py` with `pydantic-settings` reading `.env`:
   `db_path`, `log_level`, `whisper_model_size`, `embedding_model`, `llm_provider`,
   `llm_api_key`, `llm_model`, `top_k`, `max_upload_mb`, `max_audio_seconds`,
   `api_base_url`, `escalation_confidence_threshold`, `allow_llm_explanation`.
2. Validate bounds and paths; never print secrets in repr; test defaults and override.

### Step 3 - Storage

1. Write `schema.sql` from [07_DATABASE_DESIGN.md](07_DATABASE_DESIGN.md); enable
   `PRAGMA foreign_keys=ON` on connections.
2. `db.py`: connection factory, `init_db(path)`, transaction helper, row factory.
3. `repository.py`: case, patient info, resources, routes, recommendations,
   protocols, logs; parameterized SQL only.
4. `audit.py`: `append(event)` assigning next `seq` per case atomically; `list_for_case`;
   test ordering/uniqueness.
5. `seed_db.py`: load fixtures from `data/` in one transaction; idempotent or
   documented reset flag.
6. Tests with `tmp_path` SQLite; constraints, FK, round-trip, SQL-injection payload.

### Step 4 - API

1. `main.py:create_app(...)` dependency factory (see
   [18_INTEGRATION_GUIDE.md](18_INTEGRATION_GUIDE.md)).
2. `errors.py`: domain exception classes and handlers producing the envelope; add
   request/correlation id middleware; safe 500 responses.
3. Implement endpoints in [15_BACKEND_API_DESIGN.md](15_BACKEND_API_DESIGN.md):
   text, audio, get case, transcript edit, fields update, ambulances, hospitals,
   recommendation, approve, reject, audit logs, evaluation summary, health.
4. Ensure review endpoints enforce state transitions and emit audit events; no other
   path sets approved/rejected.
5. API tests with fake services and temp DB for success, validation, conflict/404,
   and side effects.

### Step 5 - Data engineering

1. `validate_data.py`: validate scenario JSONL, CSV resources, graph connectivity,
   protocol provenance, no real PII patterns; fail with clear messages.
2. Coordinate with M2/M3/M4 on fixture formats; do not edit their data semantics
   without agreement.

## 7. Testing Responsibilities

- Unit: contracts, settings, repositories, audit ordering, state machine.
- API: every endpoint with success/error/side-effect assertions, no network.
- Integration: full workflow test with fakes and temp DB (co-authored with M4).
- Security: parameterized SQL test, oversized/invalid payload, error envelope leaks.
- Run `ruff check .`, `ruff format --check .`, `mypy`, `pytest` before every PR.

## 8. Documentation Responsibilities

- `07_DATABASE_DESIGN.md` and `15_BACKEND_API_DESIGN.md` kept in sync with code.
- Architecture diagrams, ERD, DFD.
- OpenAPI usage instructions, error codes, state machine.
- Update `project-status.md` when backend features are actually implemented/tested.
- README setup and API links.

## 9. Integration Responsibilities

- Publish contracts before others code against them.
- Provide temporary repositories and fakes early.
- Wire agent/services into `create_app`; help M4 connect UI client.
- Review PRs touching `core/`, `config/`, `storage/`, `api/`.
- Own merge coordination and release tagging.

## 10. Task List (Personal)

| ID | Task | Est. hrs | Depends |
|---|---|---:|---|
| M1-01 | Requirement/architecture docs & diagrams | 7-10 | - |
| M1-02 | Shared contracts + tests | 8-10 | M1-01 |
| M1-03 | Settings + tests | 3-4 | M1-02 |
| M1-04 | Schema + DB helpers + seed | 10-14 | M1-02 |
| M1-05 | Repositories + audit | 8-10 | M1-04 |
| M1-06 | Data validation script | 5-7 | fixtures |
| M1-07 | App factory + error envelope | 4-6 | M1-02 |
| M1-08 | Emergency/text/audio endpoints | 8-10 | M1-07, M2/M3 |
| M1-09 | Resource/recommendation endpoints | 4-6 | M1-08, M4 |
| M1-10 | Review/audit/evaluation endpoints | 6-8 | M1-05, M3 |
| M1-11 | API + storage tests | 8-10 | M1-08..10 |
| M1-12 | Integration support + review | 6-8 | all |
| M1-13 | Docs, viva, release | 8-10 | end |

## 11. Presentation and Viva

Present problem/scope, architecture, workflow, backend/API, database/audit,
security boundaries. Prepare to draw ERD/architecture, explain Pydantic/FastAPI DI,
state machine, parameterized SQL, audit ordering, error envelope, and why you did
not use React/PostgreSQL/Docker.

## 12. Definition of Done

- All owned tests pass offline; CI green.
- API docs match implemented routes and errors.
- No endpoint allows self-approval or leaks internals.
- Schema/seed reproducible from a fresh clone.
- Integration workflow test passes with fakes and temp DB.
- README/project status accurately marks backend features implemented only when
  verified by tests.
