# Team Member 1 - Viva and Release Preparation

**Project:** Multimodal Emergency Triage Agent (academic simulation)
**Member:** 1 - System Architecture, Backend, Database and Data Engineering
**Developer:** Md. Salman Rohoman Nayeem
**Branch:** `salman` (release-ready; merge into `main` pending explicit confirmation)

> Academic simulation only. No diagnosis, treatment, real dispatch, real patient data
> or clinical validation. Every recommendation requires human review.

## 1. What Is Implemented

| Area | Evidence | Verified by |
|---|---|---|
| Architecture, diagrams, DFD, sequence, ERD, open decisions | `docs/03_SYSTEM_ARCHITECTURE.md` | M1-01 review |
| Shared enums, Pydantic contracts, domain exceptions | `src/triage/core/` | `tests/unit/test_contracts.py` |
| Validated environment settings and secret handling | `src/triage/config/settings.py` | `tests/unit/test_settings.py` |
| SQLite schema, constraints, indexes, DB helpers | `src/triage/storage/schema.sql`, `db.py` | `tests/unit/test_storage.py` |
| Repositories, resources, routes, recommendations, protocols | `src/triage/storage/repository.py` | `tests/unit/test_repository.py` |
| Ordered append-only audit log | `src/triage/storage/audit.py` | `tests/unit/test_audit.py` |
| Reproducible transactional seed script | `scripts/seed_db.py` | `tests/unit/test_storage.py` |
| Synthetic dataset validation | `scripts/validate_data.py` | `tests/unit/test_validate_data.py` |
| FastAPI app factory, DI, errors, correlation IDs, routers | `src/triage/api/` | `tests/api/`, `tests/integration/` |
| Offline backend workflow with fake orchestrator | `tests/fakes.py` | `tests/integration/test_workflow.py` |

**Not implemented (other members / blocked integration):** real ASR/NLP/LLM
(`speech/`, `nlp/`, `llm/`), RAG (`rag/`), real agent/safety (`agent/`, `safety/`),
routing/resources (`routing/`, `resources/`), full Streamlit dashboard (`app/`),
index builder, evaluation runner and measured metrics, real synthetic fixtures.
`tests/fakes.py` substitutes only a deterministic test orchestrator; no fake
success is served by the default app.

## 2. Architecture in Two Minutes

- Operator uses Streamlit (planned, M4) -> FastAPI (implemented, M1).
- FastAPI validates transport input, reads injected dependencies from `app.state`,
  creates/loads cases through repositories, and calls the injected `Orchestrator`.
- Orchestrator (M3) isolates probabilistic ASR/LLM steps from deterministic tools
  (RAG, A*/Dijkstra, resource filters, safety).
- Repositories persist to SQLite inside transactions; audit events are append-only
  with `seq` assigned per case under `BEGIN IMMEDIATE`.
- Only `POST /api/reviews/{case_id}/approve|reject` can transition a case to
  `approved` or `rejected`; the transaction inserts `human_reviews`, updates case and
  recommendation status, and appends the review audit event atomically.
- Unknown/missing values remain `None`/`unknown`/`[]`; safety failures mark/flag and
  never auto-approve.

## 3. Database and Audit Defense

- Tables: cases, patient info, ambulances, hospitals, facilities, road nodes/edges,
  routes, recommendations, recommendation hospitals/sources, protocol documents/
  chunks, audit logs, human reviews, schema version.
- Constraints: FK enforcement on every connection, CHECKs for enums/ranges/capacity/
  route consistency, `UNIQUE(case_id, seq)` on audit logs, `UNIQUE(case_id)` on
  human reviews, `schema_version` primary key.
- Transactions: `BEGIN IMMEDIATE`; writes commit together or roll back together.
- Audit: no update/delete methods; payload is redacted metadata; per-case sequence is
  unique under concurrent appends (tested with threads).
- Seed: idempotent upserts, `--reset` child-first cleanup, `--init-only` schema init,
  single transaction rollback on fixture failure.

## 4. API and Error Envelope Defense

- `create_app(settings, orchestrator, cases, audit, ...)` injects dependencies;
  routes are thin and call `EmergencyService`/repositories.
- Error envelope: `{"error":{"code","message","details","correlation_id"}}` with
  stable codes (`validation_error`, `not_found`, `conflict`, `too_large`,
  `unsupported_media_type`, `service_unavailable`, `internal_error`).
- `X-Correlation-ID` is preserved or generated and returned.
- Generic 500s return `"An unexpected internal error occurred."`; stack traces,
  secrets, prompts and raw inputs are not returned.
- Audio upload validates content type/extension/size, stores under a generated
  temporary name and removes it after processing; client filenames are not used.
- `GET /api/evaluation/summary` returns an explicit `not_measured` empty state
  unless measured artifacts exist; path-like keys are stripped from artifacts.
- Auth (`API_KEY`) is not enforced yet; local-only academic scope. Do not expose
  publicly without an auth design.

## 5. Commands to Run and Verify

```powershell
# minimal offline environment used for verification (Python 3.12.7):
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy

# schema initialization / validation / seeding
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\seed_db.py --init-only
.\.venv\Scripts\python.exe scripts\validate_data.py --data-dir data
# full seed needs M2/M3/M4 fixtures under data/graph/ (not yet delivered)

# API docs/health (default app: pipeline routes safely return 503 until M3 injected)
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn triage.api.main:app --reload --port 8000
# open http://127.0.0.1:8000/docs
```

Last verified result: **178 tests passed**, Ruff check/format passed, strict MyPy
passed on 33 source files (Python 3.12.7 minimal dependency environment).

## 6. Likely Viva Questions and Answers

1. **Why this architecture?**
   Probabilistic components (ASR/LLM) must not own deterministic facts. Contracts
   define data; deterministic tools/routing/safety decide facts; storage records
   ordered evidence; review gates completion.
2. **Why FastAPI + Pydantic v2?**
   Runtime validation at API boundaries, OpenAPI generation, dependency injection
   for offline tests, and typed contracts shared with the domain.
3. **How does dependency injection work here?**
   `create_app` receives settings/orchestrator/repositories; `deps.py` reads them
   from `app.state`; tests inject `FakeOrchestrator` and temp SQLite without network.
4. **How is human approval guaranteed?**
   `SQLiteCaseRepository.set_status` rejects `approved`/`rejected`;
   `SQLiteReviewRepository.record_decision` validates `pending_review`, inserts a
   `human_reviews` row, updates case/recommendation, and appends audit in one
   transaction; `UNIQUE(case_id)` blocks duplicates; terminal edits return 409.
5. **How are audit events ordered under concurrency?**
   `append_audit_event` computes `MAX(seq)+1` per case inside `BEGIN IMMEDIATE`;
   SQLite serializes writers and `UNIQUE(case_id, seq)` backs it up. Concurrent
   append/approve tests pass.
6. **How is SQL injection prevented?**
   Value binding is parameterized (`?` placeholders); only fixed code-controlled
   table/column/order fragments are interpolated.
7. **What happens on unexpected failures?**
   Services record redacted `error` audit events where possible; new cases are
   marked `failed`; API returns a safe error envelope; stack traces and input values
   are not exposed. Recompute failure keeps the case `pending_review`.
8. **Why is `age_years=0` allowed?**
   Shared contract uses `ge=0, le=120`; schema was aligned (OD-03 provisional). Team
   confirmation is still required.
9. **How do you prevent PII in the synthetic dataset?**
   `validate_data.py` enforces `synthetic: true`, checks gold/missing consistency,
   split leakage, provenance completeness and scans for phone/email/long-ID patterns
   without echoing values. It is heuristic plus human review, not a real-name model.
10. **What is not finished and why?**
    Real ASR/NLP/RAG/agent/safety/routing, fixtures, dashboard, evaluation runner
    and measured metrics are owned by Members 2-4 or depend on them. Integration
    tests with fakes prove the backend seams; real adapter integration is explicitly
    documented as blocked.
11. **How would you add a new endpoint?**
    Add transport schema, dependency provider if needed, service/repository method
    with parameterized SQL and transactions, route with response model, tests for
    success/validation/conflict/audit side effects, docs update.
12. **How is the simulation scope enforced?**
    Disclaimer in schemas/responses/docs; no diagnosis/treatment fields; no real
    dispatch/external calls; synthetic fixtures only; LLM cannot approve or bypass
    deterministic safety; evaluation empty state until measured.

## 7. Release and Merge Checklist

See [TEAM_MEMBER_1_RELEASE_CHECKLIST.md](TEAM_MEMBER_1_RELEASE_CHECKLIST.md). The
required pre-merge gate is: full checks green, no secrets/artifacts tracked, review
of `git diff main..salman`, then explicit maintainer confirmation before merging
`salman` into `main` and pushing. No force-push or history rewrite is used.
