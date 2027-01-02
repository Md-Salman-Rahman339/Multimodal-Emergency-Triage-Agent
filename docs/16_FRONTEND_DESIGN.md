# 16 - Frontend Design

## 1. Status and Scope

**Implemented (Member 4, 2027-01-01).** The full-system Streamlit dashboard now
lives in `app/` and communicates with the FastAPI backend only through the HTTPX
client in `app/utils/clients.py`. The previous placeholder files were replaced
with the implementation described below; the empty scaffold files
`app/utils/http_session.py`, `app/utils/net.py`, and `app/utils/transport.py`
remain untouched and unused.

- **Academic simulation only.** Synthetic data. Not for real emergencies. Human
  review is required. Backend disclaimer fields remain in API responses; the
  persistent UI banner was removed from the Streamlit shell on 2027-01-01.
- `visual-mvp/` remains a separate self-contained Stage 1 prototype reading CSV
  files. The full dashboard never reads those CSVs, never displays illustrative
  evaluation numbers, and never imports backend storage/model modules.
- The default `triage.api.main:app` now wires the real text runtime through
  `triage.bootstrap` (auto-seeded synthetic fixtures, extraction, protocol
  retrieval, A*/Dijkstra routing, ambulance/hospital services, deterministic safety
  and guarded review/audit). Audio/ASR remains deferred and is reported honestly as
  `asr_failed` + unknown fields. The dashboard still renders any backend `503`
  envelope safely and never falls back to mock data.

## 2. Implemented Architecture

```text
app/
    __init__.py
    app.py                      # page config, env validation, sidebar, st.navigation,
                                # selected page runner
    config.py                   # FrontendConfig, API_BASE_URL and MAX_UPLOAD_MB validation
    pages/
        1_Emergency_Control_Center.py
        2_Emergency_Input.py
        3_Patient_Extraction.py
        4_Ambulance_Routing.py
        5_Hospital_Recommendation.py
        6_Evaluation_Dashboard.py
    components/
        __init__.py
        banner.py               # safe API error, loading/empty/read-only states
        cards.py                # metric cards, status badges, key/value, flags, missing fields
        tables.py               # pandas data tables and audit event tables
        map_view.py             # explicitly synthetic route node-sequence schematic
        review_controls.py      # approve/reject form, review status, read-only safeguards
    utils/
        __init__.py
        clients.py              # TriageAPI protocol, HttpxTriageAPI, APIError, factory
        session.py              # operator/case/session-history state helpers only
        formatting.py           # unknown-aware formatting, timestamps, labels
        constants.py            # safety text, vocabularies, status labels, audio limits
        runtime.py              # validated config + injectable client provider
        charts.py               # Plotly status/metric chart builders
        page_context.py         # case selection and query-string synchronization
        control_center.py       # control center pure aggregation helpers
        input_views.py          # text/audio/transcript validation helpers
        fields.py               # patient field form values, diffs, validation
        routing_views.py        # route comparison and ambulance display helpers
        hospital_views.py       # hospital ranking/exclusion/citation display helpers
        evaluation_views.py     # measured evaluation summary parsing helpers
```

Dependency rules enforced by review and static tests:

- `app/` imports only the standard library, `httpx`, `streamlit`, `plotly`, and
  `pandas` (plus internal `app.*` modules).
- No `subprocess`, `eval`, `exec`, `compile`, `os.system`, `shell=True`, SQLite,
  `triage` backend modules, `requests`, CSV reading, or `unsafe_allow_html=True`
  in application code.
- The only network base URL in `app/` is the validated `API_BASE_URL` default
  `http://127.0.0.1:8000`. Case IDs are URL-path-encoded; API paths are fixed
  constants.
- No secrets, API keys, tokens, or passwords are read into or stored in session
  state. Only operator context, selected case ID, recent session case summaries,
  and the runtime client object live in `st.session_state`.

## 3. Global UX and Safety Rules

- Persistent banner on every page was removed from the UI on 2027-01-01 per
  explicit owner request; backend API disclaimer fields remain in responses.
- `unknown`/`null`/missing values always render as "Unknown"; empty missing-field
  lists render as "None" because the backend computed that list. Evaluation
  absence renders as "Not yet measured".
- API errors show the backend's safe message, error code, field details if any,
  and correlation ID; raw response bodies, stack traces, and exception internals
  are never shown. Unreachable/timeout errors show a retry hint.
- Loading uses `st.spinner`; empty states give guidance to the page that creates
  data. No mock/CSV fallback exists in the full dashboard.
- Only the review endpoints can approve or reject. Terminal cases (`approved`,
  `rejected`, `failed`) render read-only and hide/disable edit, transcript-save,
  recompute, and review controls.
- All operator edits call the API; the API remains the validator. The UI never
  computes ambulance eligibility, hospital eligibility, route costs, safety
  outcomes, or review state.
- The routing map is an explicitly labelled synthetic node-sequence schematic
  because the API does not expose road-node coordinates; no fake coordinates,
  external tiles, or navigation instructions are used.

## 4. API Integration Mapping

Implemented in `app/utils/clients.py` (`TriageAPI` protocol and
`HttpxTriageAPI`). Base URL comes from `API_BASE_URL`; connect timeout is 5 s and
read timeout is 30 s. Errors parse the backend envelope
`{"error":{"code","message","details","correlation_id"}}` into `APIError`.

| Client method | HTTP request | Consumers |
|---|---|---|
| `post_text` | `POST /api/emergency/text` | Emergency Input (page 2) |
| `post_audio` | `POST /api/emergency/audio` (multipart `file`, `operator_id`, `language`) | Emergency Input (page 2) |
| `get_case` | `GET /api/emergency/{case_id}` | Pages 1-5 |
| `update_transcript` | `POST /api/emergency/{case_id}/transcript` | Emergency Input transcript editor |
| `update_fields` | `PUT /api/emergency/{case_id}/fields` | Patient Extraction (page 3) |
| `list_ambulances` | `GET /api/ambulances` (optional `status`) | Control Center, Ambulance Routing |
| `list_hospitals` | `GET /api/hospitals` | Control Center, Hospital Recommendation |
| `post_recommendation` | `POST /api/recommendations` | Hospital Recommendation recompute action |
| `approve` | `POST /api/reviews/{case_id}/approve` | Hospital Recommendation review form |
| `reject` | `POST /api/reviews/{case_id}/reject` | Hospital Recommendation review form |
| `audit_logs` | `GET /api/audit-logs` (`case_id`, `event_type`, `limit`) | Client/test coverage (audit tables also render case audit events) |
| `evaluation_summary` | `GET /api/evaluation/summary` | Evaluation Dashboard (page 6) |
| `health` | `GET /api/health` | Client/diagnostics coverage |

Audio uploads map filename suffixes `.wav/.mp3/.m4a/.ogg` to the backend's
allowlisted content types; filenames are reduced to basenames. Invalid types or
oversized files show UI validation errors before submission, and backend
`413`/`415`/`422` errors remain authoritative.

## 5. Six Implemented Pages

### 5.1 Emergency Control Center (`1_Emergency_Control_Center.py`)

- Loads `GET /api/ambulances`, `GET /api/hospitals`, and the selected case detail
  if one is selected.
- Metrics: session case count, pending-review count, available ambulances, open
  hospitals, selected-case flag count. All values come from API responses and
  session history populated from API responses.
- Plotly charts: session case status distribution and simulated ambulance status.
- Selected case panel: status, ID, input type, timestamps, review requirement,
  disclaimer, missing fields, flags, audit event table.
- Session history is explicitly labelled session-only because the backend has no
  case-list endpoint.
- Empty state guides to page 2; API failure shows the safe error banner.

### 5.2 Emergency Input and Audio Processing (`2_Emergency_Input.py`)

- Text intake: example synthetic Bangla input, text area, submit disabled for
  empty/overlong input, submit only on button click (never on rerun).
- Audio intake: uploader restricted to WAV/MP3/M4A/OGG, configured size hint from
  `MAX_UPLOAD_MB`, client-side validation, multipart submit on button click.
- Processing result: case ID, status, input type, review requirement, missing
  fields, flags, transcript (if present), model-reported ASR metadata, disclaimer.
- Transcript section: shows raw text, ASR transcript, edited transcript, ASR
  metadata; editable transcript form calls `POST .../transcript` only on save;
  shows change/audit note and updated fields; terminal cases are read-only.
- New case ID is selected in session state and query string.

### 5.3 Patient Information Extraction (`3_Patient_Extraction.py`)

- Displays case status, extraction method, model-reported/uncalibrated
  confidence caption, backend missing-field list, flags.
- Form: location text, location node ID (free text because no node-list endpoint
  exists; backend validates), symptom multiselect (shared vocabulary plus any
  existing values), nullable age number input where a blank value preserves
  `unknown` (entered value is saved directly), enum
  selectors for consciousness and breathing including `unknown`, operator ID.
- Sends only changed fields through `PUT .../fields`; no-op saves are not sent;
  control characters/oversized/invalid values are rejected locally and by the
  backend; API validation errors show field details safely.
- Terminal cases render read-only field values and hide the form.

### 5.4 Ambulance Routing and Optimization (`4_Ambulance_Routing.py`)

- Loads `GET /api/ambulances` and case detail; shows selected ambulance from the
  stored recommendation, all simulated ambulances (including busy/offline) with
  backend selection marker, and explicit text status.
- Compares stored A* and Dijkstra routes: found, simulated cost, distance,
  explored nodes, runtime, path. No local route computation or availability
  filtering occurs.
- Synthetic route sequence schematic for the stored A* path; no-path and
  no-routing-results states are explicit. Route cost is labelled simulated, not a
  real dispatch ETA.

### 5.5 Hospital Recommendation (`5_Hospital_Recommendation.py`)

- Displays stored recommendation summary/status/selected IDs/reasons/flags,
  protocol citation rows from stored sources, eligible ranked hospital rows,
  excluded hospital rows with API-provided reasons, and full simulated hospital
  directory with facilities.
- Eligibility, ranking, exclusions, and costs come only from stored API data; the
  UI does not compute them.
- Recompute button is offered only for `pending_review` cases and calls
  `POST /api/recommendations`.
- Approve/reject form requires a reviewer; calls review endpoints through
  `review_controls.py`; success refreshes the page to read-only terminal state;
  `409 conflict` shows the safe API message, correlation ID, and refresh hint.

### 5.6 AI Evaluation Dashboard (`6_Evaluation_Dashboard.py`)

- Calls only `GET /api/evaluation/summary`.
- Not-measured state (`status == "not_measured"` or missing/empty metrics) shows
  "Not yet measured" plus a table listing every metric group with status "Not yet
  measured"; no charts and no demo numbers.
- Measured state shows run metadata (Run ID, Run date, Config, Sample size, with
  "Unknown" when absent from the artifact) and documented metric groups: WER,
  extraction P/R/F1, retrieval Precision@K/Recall@K/attribution, tool-call
  accuracy/invalid rate, A* vs Dijkstra, latency p50/p95, safety failures, plus
  any other measured keys. Numeric groups get bar charts built directly from the
  payload; groups without data show "Not yet measured".
- `503`/invalid artifact errors show the safe API error banner.

## 6. Session State and Formatting

- Session keys: `operator_id` (default `operator`), `current_case_id`,
  `recent_cases` (bounded to 20 summaries from API responses), plus the runtime
  API client and test-injected fake client. Query-string `case_id` is resolved on
  page load and updated when a case is selected.
- `session.py` is pure and presentation-only; `page_context.py` wraps query
  synchronization for Streamlit.
- `formatting.py` converts null/empty/non-finite values to explicit labels,
  timestamps to UTC, confidence with "model-reported, uncalibrated", and audit
  payloads deterministically.

## 7. Error, Loading and Empty States

| State | Implemented behaviour |
|---|---|
| Loading | `st.spinner` around API calls; submissions require explicit button press |
| API unreachable/timeout | Safe `APIError` with retry hint; no CSV/mock fallback |
| 404 case | Explicit not-found state, button guidance to page 2, cleared selection/query param |
| 404/409 review | Safe API message + correlation ID; conflict shows refresh hint; terminal state refreshes to read-only |
| 413/415 audio | Local hint validation plus backend safe error rendering |
| 422 validation | Local form errors and backend field details shown safely |
| No evaluation artifacts | Every metric group "Not yet measured" |
| No eligible hospital/route | Explicit empty/no-path message with API-provided reasons |

## 8. Testing and Quality Verification

Implemented tests:

- `tests/frontend/test_config.py` - env URL and upload-limit validation.
- `tests/frontend/test_clients.py` - every endpoint mapping, multipart upload,
  error envelope parsing, invalid responses, timeout/network failures, factory
  and context-manager behaviour (offline `httpx.MockTransport`).
- `tests/frontend/test_session.py`, `test_formatting.py` - session helpers and
  unknown-aware formatting.
- `tests/frontend/test_page_context.py` - case context/query resolution and
  runtime client provider.
- `tests/frontend/test_components.py` - error formatting, table normalization,
  audit rows, synthetic route figure, Plotly charts, review eligibility helpers.
- `tests/frontend/frontend_fakes.py` - deterministic in-memory `FakeTriageAPI`
  used only by tests.
- Page tests: `test_control_center.py`, `test_emergency_input.py`,
  `test_patient_extraction.py`, `test_ambulance_routing.py`,
  `test_hospital_recommendation.py`, `test_evaluation_dashboard.py` (Streamlit
  `AppTest` with injected fake client, empty/error/terminal/review states).
- `tests/frontend/test_app_shell_and_safety.py` - app shell navigation/banner-removal
  regression, invalid config error, full intake -> edit -> approve UI flow, static
  forbidden operation/import/URL checks, session secret checks.
- `tests/integration/test_frontend_api.py` - real `HttpxTriageAPI` against the
  FastAPI app via `TestClient`: text/audio workflows, transcript/field updates,
  approve/reject, duplicate 409, validation 404/415/422, unavailable-orchestrator
  503, and measured evaluation artifact reading.

Commands (from repository root):

```powershell
$env:PYTHONPATH = "src"
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy
```

Latest verification: **603 passed** offline (395 backend baseline + 154 frontend
tests + backend/runtime/integration and evaluation-runner tests), `ruff check .`
passed, `mypy` passed with no issues in 69 source files, and frontend/test/source
formatting passed. The full-repository `ruff format --check .` still reports only
the pre-existing unrelated baseline formatting issue in
`docs/member_2_task_left.md` (Member 2 documentation), which was not modified.

## 9. Known Limitations and Backend Dependencies

- No backend case-list endpoint exists; the control center uses session-only case
  history populated from real API responses. A browser refresh loses prior
  session history unless the case ID is present in the query string.
- `GET /api/emergency/{case_id}` exposes recommendation summary, routes,
  hospital entries, sources, review, and audit events, but not the full original
  `AmbulanceRecommendation`/`HospitalRecommendation` exclusion lists; the UI
  renders only the stored entries it receives.
- No API endpoint exposes road-node coordinates or location-node lists. The route
  view is a labelled schematic sequence, and location node IDs are free-text
  inputs validated by the backend.
- Evaluation artifact schema is open (`metrics` is a free-form dict); the UI maps
  known key prefixes into documented groups and shows unmatched measured keys
  under "Other measured metrics" rather than dropping them. The offline
  `scripts/run_evaluation.py --system` runner produces measured synthetic
  extraction/retrieval/routing/latency/safety metrics; WER and tool-call groups
  remain "Not yet measured" while audio is deferred and no real LLM run exists.
- The default `triage.api.main:app` wires the real text runtime; audio/ASR runtime
  wiring is deferred (audio cases record `asr_failed` and explicit unknowns).
  Optional hybrid LLM extraction requires valid `LLM_*` settings; the default
  embedding backend is deterministic offline `hash` unless `EMBEDDING_BACKEND=e5`.
- Request authentication (`API_KEY`) is not enforced by the backend yet; the
  dashboard is local academic-simulation scope only.
- Streamlit `>=1.33` is supported; the newer installed Streamlit emits a
  `use_container_width` deprecation warning (non-failing), retained for
  compatibility with the declared minimum version.
- `visual-mvp/` remains a separate Stage 1 prototype and is not wired to the API.

## 10. Manual QA Checklist

Prerequisites: `.venv` with `pip install -e ".[dev,ui,eval]"`; synthetic backend
data seeded if available.

1. Start backend: `$env:PYTHONPATH = "src"; uvicorn triage.api.main:app --reload --port 8000`.
2. Start frontend: `$env:API_BASE_URL = "http://127.0.0.1:8000"; streamlit run app/app.py`.
3. Confirm the removed safety-banner text is absent from all six pages and the
   sidebar shows the backend API URL and operator ID.
4. Page 1: verify empty-session guidance, resource metrics (0 available/empty if
   no data), and safe error state if the backend is stopped.
5. Page 2: submit synthetic Bangla/Banglish text; verify case ID is selected,
   status shown, and transcript section appears. Upload a WAV/MP3; verify
   transcript and ASR metadata display, and unsupported/oversized files show
   validation errors. Edit and save transcript; verify updated audit/fields note.
6. Page 3: verify missing fields and flags are visible; keep age unknown; correct
   one field; save; verify success and updated missing fields; confirm terminal
   case shows read-only notice and no form.
7. Page 4: verify all simulated ambulances are listed with text status, selected
   ambulance matches backend recommendation, A*/Dijkstra comparison table and
   synthetic schematic render, and no-path/no-routes states are explicit.
8. Page 5: verify eligible/excluded hospitals with reasons, citations, and
   recompute for pending case; approve and verify read-only approved state;
   repeat rejection on a fresh case; confirm duplicate/invalid decisions show the
   safe conflict message.
9. Page 6: before artifacts exist verify "Not yet measured" for every metric
   group and no charts; run
   `python scripts/run_evaluation.py --system --run-id dev-system` and verify
   measured metadata/values appear only from `experiments/<run>/metrics.json`.
10. With the backend stopped or returning 503, verify each page shows a safe
    error with correlation ID and does not show mock data.

## 11. Relationship to `visual-mvp/`

`visual-mvp/` remains a self-contained Stage 1 demonstration and is not wired to
the API or imported by `app/`. The full dashboard must not copy its illustrative
evaluation numbers or CSV loading; `app/` shows only backend-provided data and
explicit not-measured/unknown states.
