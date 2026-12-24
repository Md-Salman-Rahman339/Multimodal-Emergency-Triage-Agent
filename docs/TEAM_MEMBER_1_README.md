# Team Member 1 - Completion Summary, Routes and Usage

**Project:** Multimodal Emergency Triage Agent (academic simulation)
**Member 1:** Md. Salman Rohoman Nayeem - System Architecture, Backend, Database and
Data Engineering
**Primary branch:** `salman` (merged into `main`)

> Academic simulation only. No diagnosis, treatment, real dispatch, real patient
> data or clinical validation. Every recommendation requires human review.

**Status:** all 13 Member 1 subtasks are complete for the Member 1 owned scope and
merged into `main` (see Git history for the merge commits). Real integration with
Members 2, 3 and 4 remains blocked/documented because their modules, fixtures and
dashboard are still placeholders. No full-system metrics are claimed.

## 1. Subtask Summary

| ID | Built / files / routes | How to use | How to test |
|---|---|---|---|
| M1-01 Requirements, architecture and docs | Updated `docs/03_SYSTEM_ARCHITECTURE.md` (ownership/path mapping, component diagrams, DFD, sequence, tool boundary, ERD, failure boundaries, decisions, OD-01-OD-09); added `docs/TEAM_MEMBER_1_INITIAL_ASSESSMENT.md`, `docs/TEAM_MEMBER_1_PHASE_MAPPING.md` | Read architecture doc; section 12 tracks open decisions | Review diagrams/docs against contracts/DB/API; no code test |
| M1-02 Shared Pydantic contracts | `src/triage/core/enums.py`, `models.py`, `exceptions.py`, `protocols.py`, `__init__.py`: strict `extra="forbid"`, UTC timestamps, derived missing fields, review/approval invariants | `from triage.core.models import CaseRecord, PatientFields, ...` | `pytest -q tests/unit/test_contracts.py` (61 tests) |
| M1-03 Configuration/settings | `src/triage/config/settings.py`, `.env.example`: pydantic-settings, env override, bounds for `TOP_K`, `MAX_UPLOAD_MB`, `MAX_AUDIO_SECONDS`, threshold, URL, log level, `SecretStr` secrets, safe masking | `Copy-Item .env.example .env`; edit local `.env`; never commit; real LLM key optional for offline work | `pytest -q tests/unit/test_settings.py` (40 tests) |
| M1-04 SQLite schema/helpers/seeding | `src/triage/storage/schema.sql` (16 tables, FKs, CHECK/UNIQUE constraints, indexes, `schema_version`), `db.py` (`connect`, `init_db`, `transaction`, UTC helpers), `scripts/seed_db.py` (idempotent upserts, `--init-only`, `--reset`, single-transaction rollback) | Run `seed_db.py --init-only`; validate then seed with `--data-dir data`; full seed needs M2/M3/M4 fixtures | `pytest -q tests/unit/test_storage.py` (11 tests) |
| M1-05 Repositories and audit | `src/triage/storage/repository.py`, `audit.py`: case/patient, ambulance, hospital/facility, route, recommendation/rankings/sources, protocol metadata/chunk and review repositories; atomic approve/reject transaction; per-case ordered append-only audit under `BEGIN IMMEDIATE` | Inject into `create_app` or use `SQLiteCaseRepository(db_path)` etc. | `pytest -q tests/unit/test_repository.py tests/unit/test_audit.py` (14 + 9 tests) |
| M1-06 Synthetic dataset validation | `scripts/validate_data.py`: scenario JSONL/gold/missing fields, split-family leakage, duplicate text, graph/connectivity/weights, resource CSVs, protocol provenance/checksums, PII-like pattern checks without echoing values | `$env:PYTHONPATH="src"; python scripts/validate_data.py --data-dir data` | `pytest -q tests/unit/test_validate_data.py` (9 tests); real `data/` currently reports missing fixtures as expected |
| M1-07 App factory/errors | `src/triage/api/main.py`, `deps.py`, `errors.py`: `create_app` DI, lifespan schema init, correlation-ID middleware, standard error envelope, safe exception handlers, `/api/health`, safe 503 `_UnavailableOrchestrator` placeholder | Start API with Uvicorn; open `/docs`; inject real orchestrator via `create_app` for pipeline routes | `pytest -q tests/api/test_meta_api.py tests/api/test_api_security.py` (4 + 4 tests) |
| M1-08 Emergency/input endpoints | `src/triage/api/schemas.py`, `services.py`, `routes/emergency.py`: `POST /api/emergency/text`, `POST /api/emergency/audio`, `GET /api/emergency/{case_id}`, `POST /api/emergency/{case_id}/transcript`, `PUT /api/emergency/{case_id}/fields`; text/audio validation, generated temp filenames + cleanup, failure audit | Call via `/docs` or JSON/multipart; workflow tested with `TestClient` and `FakeOrchestrator` | `pytest -q tests/api/test_emergency_api.py` (11 tests) |
| M1-09 Resource/recommendation endpoints | `src/triage/api/routes/resources.py`: `GET /api/ambulances` (optional validated status filter), `GET /api/hospitals` (facilities), `POST /api/recommendations` (delegates to `Orchestrator.recompute`); `synthetic: true`; API does not bypass eligibility/routing rules | Seed resources or use test fixtures; call via `/docs` | `pytest -q tests/api/test_resources_api.py` (3 tests) |
| M1-10 Review/audit/evaluation endpoints | `routes/reviews.py`, `routes/audit.py`, `routes/evaluation.py`: `POST /api/reviews/{case_id}/approve`, `POST /api/reviews/{case_id}/reject`, `GET /api/audit-logs`, `GET /api/evaluation/summary`; transactional review/audit, bounded filters, explicit `not_measured` empty state, file artifact provider strips path-like keys | Approve/reject with `{"reviewer":"operator","notes":"..."}`; query `GET /api/audit-logs?case_id=...`; evaluation returns empty state until measured `experiments/<run>/metrics.json` exists | `pytest -q tests/api/test_review_api.py tests/api/test_audit_api.py tests/api/test_meta_api.py` (4 + 3 + 4 tests) |
| M1-11 Backend/storage/API testing | Offline suite in `tests/unit/` (145 tests), `tests/api/` (29 tests), `tests/integration/` (4 tests): contracts, settings, schema/seed, repositories/audit, validation, routes, error envelope, correlation IDs, path traversal, audio limits, review concurrency, prompt injection | Run all checks from repo root | `pytest -q` - **178 passed**; Ruff/format/MyPy/sensitive-file checks pass; one upstream TestClient deprecation warning only |
| M1-12 Integration/code review | `tests/fakes.py` deterministic `FakeOrchestrator`, `tests/conftest.py`, `tests/integration/test_workflow.py`: text edit+approve, audio transcript edit+reject, prompt-injection non-approval, recompute tool-failure fail-closed, audit ordering; `docs/18_INTEGRATION_GUIDE.md` actual wiring | Use `create_app(...)` injection points; tests run offline with temp SQLite | `pytest -q tests/integration/test_workflow.py` (4 tests); real M2/M3/M4 adapters still blocked (placeholders) |
| M1-13 Docs/viva/release | Moved Member 1 completion summary here in `docs/TEAM_MEMBER_1_README.md`; updated `README.md`, `docs/03`, `07`, `08`, `15`, `17`, `18`, `19`, `20`, `INTERFACE_AGREEMENT`, `project-status`, `docs/README`; added `docs/TEAM_MEMBER_1_VIVA_AND_RELEASE.md`, `docs/TEAM_MEMBER_1_RELEASE_CHECKLIST.md`, phase mapping/assessment updates | Read viva notes and release checklist before demo/exam | Final verification + merge/push completed; working tree clean |

## 2. API Route Map

- `POST /api/emergency/text` - create text case and run pipeline
- `POST /api/emergency/audio` - validate/upload audio and run pipeline
- `GET /api/emergency/{case_id}` - full case detail (case, recommendation, sources, hospital entries, routes, review, audit, flags)
- `POST /api/emergency/{case_id}/transcript` - operator transcript correction + recompute
- `PUT /api/emergency/{case_id}/fields` - partial operator field correction + recompute
- `GET /api/ambulances` - simulated ambulances, optional `status` filter
- `GET /api/hospitals` - simulated hospitals with facilities
- `POST /api/recommendations` - recompute recommendation for existing pending-review case
- `POST /api/reviews/{case_id}/approve` / `reject` - human review decision
- `GET /api/audit-logs` - ordered audit query (`case_id`, `event_type`, `limit` 1-500)
- `GET /api/evaluation/summary` - measured artifacts or explicit `not_measured` empty state
- `GET /api/health` - safe DB/index health status

Errors use `{"error":{"code","message","details","correlation_id"}}` and return
`X-Correlation-ID`. Review/audit/state transitions are enforced server-side; only
review endpoints can set `approved`/`rejected`.

## 3. How to Use the Complete Project

```powershell
# Environment (current local .venv is Python 3.12.7 with minimal backend/test deps;
# a fresh clone can install the full declared dependencies with the command below)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ui,eval]"
Copy-Item .env.example .env   # edit locally; never commit

# Full offline verification
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe scripts\check_sensitive_files.py

# Data preparation (schema init works now; fixtures are pending from M2/M3/M4)
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\seed_db.py --init-only
.\.venv\Scripts\python.exe scripts\validate_data.py --data-dir data
.\.venv\Scripts\python.exe scripts\seed_db.py --data-dir data

# Run API and read OpenAPI docs
.\.venv\Scripts\python.exe -m uvicorn triage.api.main:app --reload --port 8000
# open http://127.0.0.1:8000/docs
```

Default module-level app serves `/docs`, `/api/health`, resource listings, audit
queries and `not_measured` evaluation summary; pipeline/recommendation routes return
safe `503 service_unavailable` until Member 3's real orchestrator is injected through
`create_app`. Full backend workflow is exercised offline by `tests/api/` and
`tests/integration/` using `FakeOrchestrator` and temporary SQLite.

## 4. Verification and Merge Record

- Offline suite: **178 tests passed**
- `ruff check .`, `ruff format --check .`, strict `mypy`, sensitive-file check passed
- No `.env`, `.sqlite`, `.faiss`, audio or model artifacts tracked
- Member 1 new commits since baseline: **30+** (all meaningful implementation,
  tests and documentation; merge history includes `salman` to `main`)
- Both `main` and `salman` are pushed to origin; no force-push/history rewrite
- Merge diff at integration: **58 files changed, 13,617 insertions(+), 261 deletions(-)**

## 5. Remaining External Blockers and Open Decisions

1. Real M2 ASR/NLP/LLM, M3 RAG/agent/safety and M4 routing/resources/dashboard are
   still placeholders; inject them through `create_app` when delivered.
2. Real synthetic fixtures are absent; running `validate_data.py`/full `seed_db.py`
   reports missing files as intended until M2/M3/M4 deliver `data/`.
3. Team ratification of `docs/INTERFACE_AGREEMENT.md` and confirmation of open
   decisions `OD-01`, `OD-02`, `OD-04`, `OD-07` remain required (`OD-03/05/07/09`
   have provisional M1-04 resolutions).
4. `API_KEY` request authentication is not enforced; local academic-simulation scope
   only - do not expose publicly without an authentication design.
5. No measured evaluation metrics exist; `/api/evaluation/summary` correctly reports
   `not_measured` and Stage 1 `visual-mvp/` evaluation values are illustrative.
6. Detailed release/viva material: `docs/TEAM_MEMBER_1_VIVA_AND_RELEASE.md` and
   `docs/TEAM_MEMBER_1_RELEASE_CHECKLIST.md`.
