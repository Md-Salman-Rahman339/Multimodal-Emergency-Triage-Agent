# Member 4 Frontend Repository Inspection

Date: 2027-01-01. Scope: Member 4 Streamlit frontend (`app/`) for the
Multimodal Emergency Triage Agent. Academic simulation only; no real emergency
use, no real patient data, and no fabricated metrics.

## 1. Repository and Git State

- Repository root: `D:\Multimodal Emergency Triage Agent`.
- Remote: `origin` -> `https://github.com/Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent.git`.
- Active development branch for this task: `salman`.
- `salman` was verified to be an ancestor of `main` and was fast-forwarded to
  `main` (`b499537`) before any new implementation commit.
- Working tree was clean before implementation started.
- No uncommitted user-owned changes were present.

## 2. Existing Frontend Scaffold

The `app/` folder is intentionally still a placeholder for the full-system UI:

| File | Current state |
|---|---|
| `app/app.py` | Placeholder docstring and TODO only. |
| `app/utils/__init__.py` | Empty package marker. |
| `app/utils/clients.py` | Empty file (intended API client location). |
| `app/utils/session.py` | Placeholder docstring only; no network/subprocess code. |
| `app/utils/formatting.py` | Does not exist yet. |
| `app/utils/http_session.py`, `net.py`, `transport.py` | Empty placeholder files left untouched. |
| Pages and components | Do not exist yet. |

The old unreviewed network/subprocess payload that previously lived in
`app/utils/session.py` is absent. The new frontend must never introduce
`subprocess`, `eval`, `exec`, arbitrary URLs, direct SQLite access, or model
imports.

`visual-mvp/` is a separate self-contained Stage 1 prototype. It reads CSV files
directly and displays illustrative evaluation numbers. The full `app/` dashboard
must not copy that behaviour; it must call the FastAPI backend only and must show
"Not yet measured" when evaluation artifacts are absent.

## 3. Backend API Contracts Observed

Source: `src/triage/api/` and `docs/15_BACKEND_API_DESIGN.md`.

Base URL: `API_BASE_URL`, default `http://127.0.0.1:8000`. Prefix: `/api`.
All errors use the envelope
`{"error": {"code", "message", "details", "correlation_id"}}`, with the same
correlation ID returned in `X-Correlation-ID`.

| Method | Endpoint | Request | Response |
|---|---|---|---|
| POST | `/api/emergency/text` | `{"text", "operator_id"}` | `EmergencyCaseResultResponse` (201) |
| POST | `/api/emergency/audio` | multipart `file`, optional `operator_id`, `language` | `EmergencyCaseResultResponse` (201) |
| GET | `/api/emergency/{case_id}` | path case ID | `CaseDetailResponse` |
| POST | `/api/emergency/{case_id}/transcript` | `{"transcript_edited", "operator_id"}` | `EmergencyCaseResultResponse` |
| PUT | `/api/emergency/{case_id}/fields` | partial field updates + `operator_id` | `EmergencyCaseResultResponse` |
| GET | `/api/ambulances` | optional `status` query filter | `AmbulanceListResponse` |
| GET | `/api/hospitals` | none | `HospitalListResponse` |
| POST | `/api/recommendations` | `{"case_id"}` | `EmergencyCaseResultResponse` |
| POST | `/api/reviews/{case_id}/approve` | `{"reviewer", "notes"}` | `ReviewResponse` |
| POST | `/api/reviews/{case_id}/reject` | `{"reviewer", "notes"}` | `ReviewResponse` |
| GET | `/api/audit-logs` | `case_id`, `event_type`, `limit` | `AuditLogListResponse` |
| GET | `/api/evaluation/summary` | none | `EvaluationSummaryResponse` |
| GET | `/api/health` | none | `HealthResponse` |

### Key contract details relevant to the UI

- `PatientFields`: `location_text`, `location_node_id`,
  `reported_symptoms` (list), `age_years` (0-120 or null), `consciousness`
  (`conscious`/`unconscious`/`unknown`), `breathing`
  (`normal`/`difficult`/`absent`/`unknown`), `missing_fields`,
  `extraction_method`, `confidence`.
- `FieldUpdateRequest` requires at least one field besides `operator_id`.
  `reported_symptoms`, `consciousness`, and `breathing` must not be null when
  supplied. `location_text`, `location_node_id`, and `age_years` may be null.
- `ReviewActionRequest` requires non-empty `reviewer`; `notes` is optional.
- Audio uploads are accepted only for WAV/MP3/M4A/OGG content types and
  extensions; the limit comes from `MAX_UPLOAD_MB` (default 25 MB).
- Error codes map to HTTP: `validation_error` 422, `not_found` 404, `conflict`
  409, `too_large` 413, `unsupported_media_type` 415, `service_unavailable`
  503, `internal_error` 500.
- The default application starts with an `_UnavailableOrchestrator` that raises
  `ServiceUnavailableError`, so intake/recompute routes return safe `503`
  responses until the real orchestrator is injected. The UI must render the
  safe message and correlation ID, not crash or fall back to mock data.
- `GET /api/evaluation/summary` returns
  `{"status": "not_measured", "metrics": null, "message": ...}` when no measured
  artifact exists. When measured, `metrics` is an open dict owned by the
  evaluation runner.
- `ReviewResponse` returns the resulting case status and review decision.
  Duplicate or out-of-state decisions return `409 conflict`.
- Resource listings include `"synthetic": true`. Ambulances expose
  `ambulance_id`, `call_sign`, `status`, `node_id`, `vehicle_type`,
  `crew_count`, `speed_kmph`, `equipment`, `fuel_pct`. Hospitals expose
  `hospital_id`, `name`, `node_id`, `ed_active`, `capacity`, `ed_beds_free`,
  `status`, `facilities`, optional `latitude`/`longitude`, `notes`.

## 4. Gaps That the Frontend Must Handle Honestly

1. There is no `GET /api/emergency` list endpoint. Recent cases on the control
   center come from **session history populated only from real API responses**
   for the current operator session, never from CSV or invented records.
2. `CaseDetailResponse` exposes stored `recommendation` summary, `routes`,
   `hospital_entries`, `sources`, `review`, and audit events, but not the full
   `AmbulanceRecommendation`/`HospitalRecommendation` objects including the
   original exclusion lists. The routing page shows stored routes and resource
   status; the hospital page shows stored eligible/excluded entries and reasons.
   Missing data is shown as "Not yet computed" or "Unknown", not fabricated.
3. The API does not expose road-graph node coordinates. The routing map is
   therefore an explicitly labelled **synthetic schematic route sequence** using
   node IDs in route order, not a geographic map.
4. Evaluation artifacts are currently absent. The evaluation page must show
   "Not yet measured" for every metric group until a real runner writes
   `experiments/<run>/metrics.json`.
5. Terminal cases (`approved`, `rejected`, `failed`) must render read-only in
   the UI and must not offer edit/review controls. No UI code mutates status
   directly; only review endpoints can approve or reject.

## 5. Baseline Quality State Before Frontend Work

Commands run from repository root with `$env:PYTHONPATH = "src"`:

| Check | Baseline result |
|---|---|
| `pytest -q` | 395 passed, 1 third-party deprecation warning |
| `ruff check .` | Passed |
| `mypy` | Success, no issues in 57 source files |
| `ruff format --check .` | Pre-existing failure in `docs/member_2_task_left.md` (not touched by Member 4) |

The pre-existing formatting failure is in Member 2 documentation owned by
another member and is recorded as a baseline issue rather than silently
rewritten.

## 6. Environment Observations

- Python environment: `.venv` (Python 3.12).
- `httpx` is available for the API client and offline mocked transport tests.
- `streamlit` and `plotly` are optional `ui` extras declared in `pyproject.toml`
  and installed locally for UI tests.
- `pyproject.toml` configures Ruff over `src`, `tests`, `scripts`, `app` and
  MyPy over `src/triage`.
- Existing test fixtures (`tests/fakes.py`, `tests/conftest.py`) provide a
  deterministic fake orchestrator and temporary SQLite backend that can be used
  to integration-test the HTTPX client without network access.

## 7. Security Constraints Reaffirmed

- Frontend code may only perform HTTP requests to the configured
  `API_BASE_URL` endpoints listed above; no arbitrary host allow-listing from
  user input.
- No `subprocess`, `eval`, `exec`, filesystem writes, or direct SQLite/model
  imports in `app/`.
- Do not render unescaped HTML from API strings; Streamlit Markdown is used with
  safe text or escaped values.
- Do not display secrets or arbitrary exception tracebacks; show the backend's
  safe error message and correlation ID.
- Do not store API keys or secrets in `st.session_state`; only presentation
  context (`operator_id`, current case ID, recent session case summaries, and an
  injectable client object for same-process tests) is allowed.
