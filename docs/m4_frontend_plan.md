# Member 4 Frontend Implementation Plan

This plan converts `docs/16_FRONTEND_DESIGN.md` and
`docs/m4_frontend_inspection.md` into an implementation sequence for the
full-system Streamlit dashboard. Academic simulation only; all decisions remain
human-reviewed and API-backed.

## 1. Architecture

```text
app/
    __init__.py                 # package marker for tests/imports
    app.py                      # page config, navigation shell, safety banner
    config.py                   # validated env configuration (API URL, limits)
    pages/
        1_Emergency_Control_Center.py
        2_Emergency_Input.py
        3_Patient_Extraction.py
        4_Ambulance_Routing.py
        5_Hospital_Recommendation.py
        6_Evaluation_Dashboard.py
    components/
        __init__.py
        banner.py               # safety banner, safe API errors, headers, empty states
        cards.py                # metric cards, status badges, key/value rows
        tables.py               # generic, audit, route, resource, metric tables
        map_view.py             # synthetic route sequence figure (no fake coordinates)
        review_controls.py      # human approve/reject form and read-only states
    utils/
        __init__.py
        clients.py              # TriageAPI protocol + HTTPX implementation + APIError
        session.py              # presentation-only session state helpers
        formatting.py           # unknown-aware formatting and safe display helpers
        constants.py            # allowed vocabularies, status labels, audio limits
        runtime.py              # lazy frontend config/client provider for Streamlit
        charts.py               # Plotly figure builders (status + metric charts)
        fields.py               # patient field diff/form helpers
        input_views.py          # intake validation and upload helpers
        control_center.py       # control center metric/chart data helpers
        routing_views.py        # route comparison and selection helpers
        hospital_views.py       # hospital ranking/table join helpers
        evaluation_views.py     # measured evaluation summary parsing helpers
        page_context.py         # shared page case resolution helpers
```

Frontend rules:

1. `app/` imports only the standard library, `httpx`, `streamlit`, `plotly`,
   and `pandas`. It never imports `triage.storage`, AI models, or SQLite.
2. All data comes from `TriageAPI` methods mapped 1:1 to the FastAPI routes.
3. No fake API responses or hardcoded evaluation metrics exist in `app/`;
   deterministic fakes are confined to tests.
4. Terminal cases are read-only. Only the review endpoint calls can change a
   case to approved/rejected.
5. Unknown/null values always render as `Unknown`; missing evaluation data
   renders as `Not yet measured`.

## 2. API Client Mapping

| Client method | HTTP request | Main UI consumer |
|---|---|---|
| `post_text` | `POST /api/emergency/text` | Emergency Input |
| `post_audio` | `POST /api/emergency/audio` | Emergency Input |
| `get_case` | `GET /api/emergency/{case_id}` | Pages 1, 2, 3, 4, 5 |
| `update_transcript` | `POST /api/emergency/{case_id}/transcript` | Emergency Input |
| `update_fields` | `PUT /api/emergency/{case_id}/fields` | Patient Extraction |
| `list_ambulances` | `GET /api/ambulances` | Control Center, Ambulance Routing |
| `list_hospitals` | `GET /api/hospitals` | Control Center, Hospital Recommendation |
| `post_recommendation` | `POST /api/recommendations` | Hospital Recommendation |
| `approve` | `POST /api/reviews/{case_id}/approve` | Hospital Recommendation |
| `reject` | `POST /api/reviews/{case_id}/reject` | Hospital Recommendation |
| `audit_logs` | `GET /api/audit-logs` | Control Center, detail panels |
| `evaluation_summary` | `GET /api/evaluation/summary` | Evaluation Dashboard |
| `health` | `GET /api/health` | Shell/diagnostics (optional) |

Client behaviour:

- Base URL comes from `API_BASE_URL` (default `http://127.0.0.1:8000`),
  validated to `http`/`https` with a host.
- Connect/read timeouts are explicit.
- Non-2xx responses parse the backend error envelope into a typed `APIError`
  carrying `status_code`, `code`, `message`, `details`, and `correlation_id`.
- Timeouts and connection failures become safe `APIError` instances with a
  user-facing message; raw exceptions or response bodies are never dumped.
- Multipart uploads set an allowlisted content type from the filename suffix,
  with hint text matching backend limits; the backend remains the validator.

## 3. Page Data and State Plan

### Page 1 - Emergency Control Center

- Data: current case detail (if selected), `GET /api/ambulances`,
  `GET /api/hospitals`; session recent-case summaries (populated only from API
  responses); selected case audit events.
- Widgets: metric cards (session cases, pending review, available ambulances,
  open hospitals, selected case flags), Plotly charts for session case status
  and ambulance status, recent activity table, case status badge, audit table.
- States: no cases guidance to page 2; API unreachable error banner; no
  fabrication of backend-wide case counts.

### Page 2 - Emergency Input and Audio Processing

- Data: `POST /api/emergency/text`, `POST /api/emergency/audio`,
  `GET /api/emergency/{case_id}`,
  `POST /api/emergency/{case_id}/transcript`.
- Widgets: text area with example, disabled empty submit, audio uploader with
  type/size hints, submit forms (never auto-submit on rerun), processing status,
  transcript/ASR metadata display, editable transcript form, read-only notice
  for terminal cases.
- State updates: store returned `case_id` in session and query param; record
  session history entry from API response.

### Page 3 - Patient Information Extraction

- Data: case detail; `PUT /api/emergency/{case_id}/fields`.
- Widgets: location text/node inputs, symptom multiselect with vocabulary plus
  existing values, nullable age with explicit unknown toggle, consciousness and
  breathing selectors including `unknown`, missing-fields list, extraction
  method/confidence labelled model-reported and uncalibrated, flags, operator ID,
  save button.
- Behaviour: compute only changed fields before calling API; validation errors
  from the API are displayed safely; terminal cases render read-only; unknowns
  stay unknown unless the operator explicitly sets a value.

### Page 4 - Ambulance Routing and Optimization

- Data: case detail routes/recommendation, `GET /api/ambulances`.
- Widgets: full ambulance table with status, selected ambulance card,
  A* vs Dijkstra comparison table (cost, distance, explored nodes, runtime,
  path), ETA from stored A* cost, synthetic route sequence schematic, no-path
  message, "Not yet computed" empty state.

### Page 5 - Hospital Recommendation and Human Review

- Data: case detail recommendation/hospital entries/sources/review, hospital
  listing, review endpoints, optional recompute for pending cases.
- Widgets: hospital status/facility table, eligible ranked list with stored
  costs, excluded list with API-provided reasons, recommendation explanation
  with citation entries, flags, approve/reject form, review decision display.
- Behaviour: UI never computes eligibility; after a decision the form is
  disabled via refreshed status/review; duplicate conflict messages come from
  the API error envelope.

### Page 6 - AI Evaluation Dashboard

- Data: `GET /api/evaluation/summary` only.
- Widgets: not-measured panel when `status == "not_measured"` or metrics is
  null; when measured, run metadata (id/date/config/sample size if present),
  metric-group tables and charts built only from payload values, raw-measured
  fallback table for additional runner keys.
- Behaviour: every absent metric group is labelled "Not yet measured"; no
  illustrative/demo values are ever displayed.

## 4. Shared Error and Loading Behaviour

- Every page wraps API calls in `st.spinner` and catches `APIError` to show a
  safe banner (message, code, correlation ID, optional field details).
- 503 responses show the backend safe message and a retry hint, not mock data.
- 404 case views offer guidance back to page 2.
- 409 review conflicts refresh the case so the UI reflects current state.
- 422 validation details are displayed next to the form/save area.

## 5. Testing Plan

1. Unit tests for config parsing, formatting, session helpers, field diffs,
   control-center summaries, routing/hospital display joins, and evaluation
   parsing; no network access.
2. HTTPX client tests using `httpx.MockTransport` for every endpoint mapping,
   multipart audio payload, error envelope parsing, timeout/network failures,
   and malformed JSON handling.
3. Backend integration test wrapping the FastAPI test application with the real
   `HttpxTriageAPI` client (in-process, no network) to verify text intake, case
   detail, field edit, review and conflict handling.
4. Streamlit `AppTest` smoke tests (skipped only if optional UI extras are
   unavailable) for page rendering with an injected fake client, empty states,
   API error states, terminal read-only states, and review action calls.
5. Manual QA checklist documented after implementation with backend/frontend
   startup commands and a walkthrough of all six pages.

## 6. Security and Safety Checklist

- Persistent banner text: "Academic simulation only. Synthetic data. Not for
  real emergencies. Human review required."
- No secrets in code or session state; only `API_BASE_URL` and limits from env.
- No `subprocess`, `eval`, `exec`, arbitrary URLs, or direct DB access.
- No fabricated evaluation metrics or mock fallback data in `app/`.
- Human approval only through review endpoints; terminal cases read-only.
- Synthetic map/schematic clearly labelled; no external tile requests.

## 7. Implementation Sequence

Commits are organized into coherent milestones: repository inspection and plan,
configuration and test harness, HTTPX API client and its tests, session and
formatting utilities, shared components, app shell/navigation, each of the six
pages with page-specific helpers and tests, hidden-coupling/quality checks,
integration verification, and documentation/QA updates. Every milestone leaves
the repository passing Ruff, MyPy and pytest for the touched scope.
