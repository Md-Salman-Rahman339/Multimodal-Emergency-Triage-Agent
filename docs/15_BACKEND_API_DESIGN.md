# 15 - Backend API Design

## 1. Status

**Implemented (M1-07..M1-10, 2026-12-24; full runtime wiring 2027-01-01).** The
FastAPI application factory, dependency providers, transport schemas, error
handlers, correlation-ID middleware and all documented routers exist in
`src/triage/api/` and are tested offline with fake adapters, the real runtime and
temporary SQLite databases. The module-level `app` now uses
`triage.bootstrap.build_default_application`: startup seeds synthetic fixtures when
needed, loads the synthetic road graph/resources/protocol chunks and wires the real
`TriageOrchestrator` (regex or optional hybrid extraction, FAISS retrieval, A*/Dijkstra
routing, ambulance/hospital services, deterministic safety, SQLite repositories).
Audio/ASR remains deliberately deferred: the default runtime has no ASR adapter, so
audio uploads return a pending-review case with `asr_failed` and all missing fields
rather than claiming a transcript. The Stage 1 `visual-mvp/` remains separate and
still reads CSV files directly. Owner: Member 1 with M4 integration.

### 1.1 Implemented Contract Notes

- **Factory and DI:** `create_app(settings, orchestrator, cases, audit, ...)`
  accepts injected orchestrator/repositories and optional evaluation provider,
  experiments directory, audio temp directory, `index_loaded` health flag and
  startup tasks. `deps.py` reads dependencies from `app.state`; routers do not
  construct AI adapters or write SQL.
- **Default runtime composition:** `src/triage/bootstrap.py` (`build_runtime`,
  `LazyBackendRuntime`, `build_default_application`) seeds fixtures idempotently
  (`ensure_seeded_database`), loads the graph from SQLite (CSV fallback), builds
  `AmbulanceService`, `HospitalService`, `AStarDijkstraComparator`, the protocol
  `ProtocolIndex`/`FAISSRetriever` with SQLite chunk persistence, chooses
  `RegexExtractor` unless valid `LLM_*` settings exist (then `HybridExtractor`), and
  injects catalogs, graph node IDs, location aliases, thresholds and `TOP_K`
  (clamped to tool limit 10) into `TriageOrchestrator`. Health reports
  `index_loaded: true` after startup initialization.
- **Runtime settings:** `DATA_DIR` (`./data`), `EMBEDDING_BACKEND`
  (`hash` deterministic offline default; `e5` for multilingual-e5), 
  `PROTOCOL_INCLUDE_DRAFTS` (`true` for labelled draft simulation corpus) and
  `AUTO_SEED_DATA` (`true`) were added with validation and tests.
- **Application service:** `api/services.py` handles case creation, audio upload
  validation/temp storage, operator transcript/field edits, recommendation
  recomputation, failure audit recording and aggregated case-detail loading. After
  each pipeline/recompute outcome it persists stored recommendation sources
  (only chunks present in SQLite), hospital ranking/exclusion rows (only hospitals
  present in SQLite) and A*/Dijkstra route rows so `GET /api/emergency/{case_id}`
  returns complete detail data. Routes stay transport-focused.
- **Actual response models:** `EmergencyCaseResultResponse` is returned by
  `POST /api/emergency/text`, `POST /api/emergency/audio`,
  `POST /api/emergency/{case_id}/transcript`,
  `PUT /api/emergency/{case_id}/fields`, and `POST /api/recommendations`.
  `GET /api/emergency/{case_id}` returns `CaseDetailResponse` with case,
  recommendation, sources, hospital entries, routes, review, audit events, flags,
  missing fields, review requirement and disclaimer. Approve/reject return
  `ReviewResponse`; audit query returns `AuditLogListResponse`; resource listings
  return `AmbulanceListResponse`/`HospitalListResponse` with `synthetic: true`.
- **Error envelope:** every error returns
  `{"error":{"code","message","details","correlation_id"}}`; request/correlation IDs
  are preserved or generated and returned in `X-Correlation-ID`. Unexpected
  exceptions return a safe 500 `internal_error` envelope with no stack trace,
  prompt, key or raw input. Missing synthetic fixture data at startup maps to a
  safe `503 service_unavailable`.
- **Audio uploads (deferred ASR):** the API validates content type against an
  allowlist (`wav`/`mp3`/`m4a`/`ogg`), enforces `MAX_UPLOAD_MB`, ignores the client
  filename for storage, writes a generated temporary name, creates a case with
  `audio_ref`, and removes the temp file in `finally`. With the deferred ASR
  adapter, the orchestrator records `asr_failed` (and safe error audit metadata)
  and proceeds with explicit unknowns/missing fields; transcript remains `null`.
- **Review gate:** `POST /api/reviews/{case_id}/approve|reject` requires `reviewer`
  and calls the transactional review repository. Default `create_app` wraps the
  injected review repository with `GuardedReviewRepository` and the injected audit
  repository with `GuardedAuditRepository` unless already guarded. Automated
  reviewer identities (`agent`, `system`, `bot`, `orchestrator`, etc.) are rejected
  with `409 conflict`; audit payloads are redacted and writes fail closed. Only
  `pending_review` cases with a pending recommendation can be decided;
  duplicate/invalid decisions return `409 conflict`; terminal cases reject edits
  and recomputation with `409`.
- **Resource/recommendation correctness:** listing endpoints read simulated
  resources from SQLite. Member 4 deterministic services (`AStarDijkstraComparator`,
  `AmbulanceService`, `HospitalService`) compute routing, filtering, selection and
  exclusion reasons with deterministic tie-breaking; the API never bypasses them.
  `POST /api/recommendations` delegates to `Orchestrator.recompute`.
- **Evaluation summary:** `GET /api/evaluation/summary` returns
  `{"status":"not_measured","metrics":null,"message":"No evaluation run has been
  recorded."}` when no artifacts exist. The file-backed provider reads the newest
  `experiments/*/metrics.json` if present, sets `status="measured"` when absent in
  the artifact, strips path-like keys, and returns `503 service_unavailable` for
  unreadable/invalid artifacts; it never returns illustrative numbers.
  `python scripts/run_evaluation.py --system [--run-id ...]` runs the offline
  synthetic system evaluation and writes that artifact (extraction, retrieval,
  A*/Dijkstra comparison, end-to-end latency and safety counts; WER omitted while
  audio is deferred).
- **Auth/local scope:** `API_KEY` exists in settings but request authentication is
  not enforced yet. The backend is local academic-simulation scope only; do not
  expose it publicly without an authentication/authorization design.

Base URL (local): `http://127.0.0.1:8000`. OpenAPI docs generated by FastAPI at
`/docs` once implemented. All responses are JSON except audio upload multipart.

## 2. Conventions

- JSON fields `snake_case`; timestamps ISO-8601 UTC.
- IDs are UUID strings unless noted.
- Success responses return the resource or a small envelope; errors use a common
  envelope:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Human-readable safe message",
    "details": [{"field": "text", "reason": "must not be empty"}],
    "correlation_id": "uuid"
  }
}
```

- Error codes: `validation_error` (422), `not_found` (404), `conflict` (409),
  `too_large` (413), `unsupported_media_type` (415), `service_unavailable` (503),
  `internal_error` (500; never leaks stack traces/prompts/keys).
- Validation is performed by Pydantic models in `src/triage/core/` and transport
  models in `src/triage/api/`.
- Caller input is untrusted data; no prompt text is constructed from it in the API
  layer beyond passing to the orchestrator.
- Dependency injection: `create_app(settings, asr, extractor, retriever, tools,
  repositories)` factory so tests inject fakes and a temp SQLite DB.

## 3. Endpoint Summary

| Method | Path | Purpose | Owner |
|---|---|---|---|
| POST | `/api/emergency/text` | Create case from Bangla/Banglish text and start pipeline | M1 |
| POST | `/api/emergency/audio` | Create case from audio, transcribe, then pipeline | M1 |
| GET | `/api/emergency/{case_id}` | Fetch full case state, fields, sources, recommendation | M1 |
| POST | `/api/emergency/{case_id}/transcript` | Operator transcript edit | M1 |
| PUT | `/api/emergency/{case_id}/fields` | Operator field correction | M1 |
| GET | `/api/ambulances` | List simulated ambulances and statuses | M1 (data M4) |
| GET | `/api/hospitals` | List simulated hospitals + facilities/status | M1 (data M4) |
| POST | `/api/recommendations` | Run/resume recommendation for an existing case | M1 |
| POST | `/api/reviews/{case_id}/approve` | Human approval | M1 |
| POST | `/api/reviews/{case_id}/reject` | Human rejection | M1 |
| GET | `/api/audit-logs` | Query audit events (filter by case_id) | M1 |
| GET | `/api/evaluation/summary` | Measured evaluation summary or empty state | M1 + M4 |
| GET | `/api/health` | Liveness/readiness | M1 |

The extra transcript/fields/health endpoints are small additions to the required
contract; mark them in OpenAPI clearly.

## 4. Endpoint Details

### 4.1 `POST /api/emergency/text`

- **Purpose:** Accept text emergency description, create case, run pipeline to
  `pending_review`.
- **Request:**

```json
{ "text": "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।",
  "operator_id": "op-demo" }
```

- **Validation:** `text` 1-2000 chars after strip; required; no control chars;
  `operator_id` optional string.
- **Response 201:**

```json
{
  "case_id": "uuid",
  "status": "pending_review",
  "patient_fields": { "...": "PatientFields" },
  "missing_fields": ["age_years", "consciousness", "breathing"],
  "retrieved_sources": [{"chunk_id": "doc::c0001", "doc_id": "doc", "title": "...",
    "source_name": "...", "similarity": 0.82, "rank": 1}],
  "ambulance_recommendation": { "...": "selected/excluded/route" },
  "hospital_recommendation": { "...": "ranked/excluded" },
  "flags": ["requires_review"],
  "requires_human_review": true,
  "audit_events": ["..."]
}
```

- **Errors:** 422 empty/too long; 503 if required dependency unavailable and cannot
  continue safely; 500 unexpected (safe envelope).
- **Testing:** API test with fake orchestrator/tools and temp DB; assert 201, status,
  events recorded; empty text 422; oversized text 422.

### 4.2 `POST /api/emergency/audio`

Implemented behavior note: content-type/extension allowlist and size limit are
enforced in the service before temp storage; empty uploads return 422
`validation_error`, unsupported media 415 `unsupported_media_type`, oversized 413
`too_large`; temp files use generated names and are removed after the request.
Duration/decoding validation and ASR metadata population depend on the injected
orchestrator/M2 preprocessor integration (see section 1.1).

- **Purpose:** Upload audio, run ASR, then same pipeline.
- **Request:** `multipart/form-data` with `file` (WAV/MP3), optional `operator_id`,
  optional `language` (default `bn`).
- **Validation:** content type allowlist; size <= 25 MB; duration <= 120 s after
  decoding; reject invalid; ignore client filename for storage.
- **Response 201:** same shape as text plus `transcript` and `asr_metadata`.
- **Errors:** 415 unsupported; 413 too large; 422 invalid audio; 503 ASR unavailable
  (case may be returned in `failed`/`pending_review` with error flag? Proposal: return
  503 and do not create an approved/processing case; or create case as `failed` with
  audit event. Choose one and document: proposal is create case, mark `failed`,
  return 503 envelope + `case_id`).
- **Testing:** bad type 415; fake ASR success 201; ASR failure path; size limit (use
  monkeypatched limit).

### 4.3 `GET /api/emergency/{case_id}`

- **Purpose:** Full case view for dashboard.
- **Response 200:** case, patient information, transcript, recommendation (if any),
  sources, routes, flags, review state, audit events summary.
- **Errors:** 404 unknown case.
- **Testing:** round-trip after text creation; unknown id 404.

### 4.4 `POST /api/emergency/{case_id}/transcript`

- **Purpose:** Operator edits transcript before extraction.
- **Request:** `{"transcript_edited": "...", "operator_id": "..."}`.
- **Validation:** case exists and not approved/rejected; length limit; non-empty.
- **Response 200:** updated case with re-extraction results.
- **Errors:** 404; 409 wrong status; 422 invalid.
- **Testing:** edit then fields update; closed case 409; audit event created.

### 4.5 `PUT /api/emergency/{case_id}/fields`

- **Purpose:** Operator corrects extracted fields; sets method `operator`.
- **Request:** `PatientFields` partial/full with `operator_id`.
- **Validation:** Pydantic; location alias/node must exist if node supplied; missing
  fields recomputed; closed case rejected.
- **Response 200:** updated fields + audit event.
- **Errors:** 404; 409; 422.
- **Testing:** correction persists; unknown remains allowed; invalid age rejected.

### 4.6 `GET /api/ambulances`

- **Purpose:** List simulated ambulances for dashboard.
- **Query:** optional `status` filter validated against enum.
- **Response 200:** `{"ambulances": [...], "synthetic": true}`.
- **Testing:** filters; invalid status 422.

### 4.7 `GET /api/hospitals`

- **Response 200:** `{"hospitals": [... with facilities ...], "synthetic": true}`.
- **Testing:** facilities nested correctly; synthetic flag present.

### 4.8 `POST /api/recommendations`

- **Purpose:** Run recomputation (e.g., after operator edits) for an existing case.
- **Request:** `{"case_id": "uuid"}`.
- **Validation:** case exists; not closed (or explicit recompute rule); fields
  present.
- **Response 200:** recommendation draft + flags; status remains `pending_review`.
- **Errors:** 404; 409; 422.
- **Testing:** recompute after field edit; closed case rejected; never returns
  `approved`.

### 4.9 `POST /api/reviews/{case_id}/approve`

- **Purpose:** Operator approves a pending recommendation.
- **Request:** `{"reviewer": "op-demo", "notes": "Reviewed synthetic draft"}`.
- **Validation:** case in `pending_review`; recommendation exists; reviewer non-empty.
- **Response 200:** `{"case_id": "...", "status": "approved", "review": {...}}`.
- **Errors:** 404; 409 if not pending or duplicate decision; 422 missing reviewer.
- **Testing:** state transition; second approve 409; approve without recommendation
  404/409; audit event recorded.

### 4.10 `POST /api/reviews/{case_id}/reject`

- **Same as approve**, status becomes `rejected`; optional `notes` recommended for
  reason; audit event `review_rejected`.

### 4.11 `GET /api/audit-logs`

- **Purpose:** Query audit events.
- **Query:** `case_id` optional; `limit` default 100 (bounded 1-500); `event_type`
  optional.
- **Response 200:** ordered events `{"events": [...]}`.
- **Testing:** ordering; filtering; bounded limit validation.

### 4.12 `GET /api/evaluation/summary`

- **Purpose:** Return **measured** evaluation summary artifacts for dashboard.
- **Response 200 (artifacts exist):** metrics with config, split checksum, run date,
  sample sizes. **Empty state:**

```json
{ "status": "not_measured", "metrics": null,
  "message": "No evaluation run has been recorded." }
```

- **Validation:** none beyond query params if added.
- **Testing:** empty state when no artifacts; when fixture artifact exists, fields
  returned; never returns illustrative values. **Do not** expose raw file paths.
- **Owner:** Member 4 computes artifacts, Member 1 exposes safely.

### 4.13 `GET /api/health`

- **Response:** `{"status": "ok", "db": "ok|error", "index_loaded": true|false}`; no
  secrets or model paths beyond non-sensitive names.

## 5. Implementation Plan (Member 1)

```text
src/triage/api/
    __init__.py
    main.py          # create_app(), uvicorn entry helper
    deps.py          # dependency providers (settings, repos, services)
    errors.py        # error envelope + exception handlers
    routes/emergency.py
    routes/resources.py
    routes/reviews.py
    routes/audit.py
    routes/evaluation.py
```

Steps:

1. Define transport request/response models in `src/triage/api/schemas/` (or reuse
   `core/` where appropriate) with Pydantic `extra="forbid"`.
2. Implement `create_app(settings, ...)` with injected dependencies; attach exception
   handlers mapping domain exceptions to the error envelope; add request/correlation
   id middleware.
3. Implement repositories and audit first or with fakes.
4. Implement routes one at a time with tests.
5. Run `uvicorn triage.api.main:app --reload` (with `PYTHONPATH=src` or installed
   package) for local docs; document exact command in README.
6. Never call LLM/models directly in routes; always call orchestrator/services.

## 6. Testing Strategy

- `tests/api/` uses FastAPI `TestClient` (or HTTPX ASGI transport) with:
  - temporary SQLite DB (fixture),
  - fake ASR/extractor/retriever/agent/tools,
  - seeded synthetic data.
- Each endpoint has at least: success, validation failure, not-found/conflict where
  applicable, and side-effect/audit assertion.
- No network in CI; real model/LLM tests marked slow/optional.
- Run `ruff`, `mypy`, `pytest` before PR.

## 7. Definition of Done for API

- OpenAPI schema generated and linked from README.
- Every endpoint has contract tests and error-envelope tests.
- No endpoint can set `approved` except the review approve action with a valid pending
  state and reviewer.
- Error responses never include stack traces, prompts, keys, or raw SQL.
- Documentation in this file matches implemented behavior; any change updates this
  file in the same PR.
