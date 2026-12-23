# 16 - Frontend Design

## 1. Status and Scope

The **full-system dashboard** in `app/` is **Planned**; `app/app.py` is a placeholder
and the `app/utils/` files are scaffolds. A **Stage 1 visual MVP** exists in
`visual-mvp/` with six working Streamlit pages using CSV data, deterministic keyword
extraction, simulated routing, and illustrative evaluation values. The full dashboard
must call FastAPI and must never present illustrative values as measured results.
Owner: Member 4 (with Member 1 for API contracts).

> Security note: `app/utils/session.py` in the repository previously contained an
> unrelated network/subprocess payload imported by `app/app.py`. It has been removed
> in the documentation branch. Never run unreviewed code from that file history.

## 2. Technology and Structure

- Streamlit (multipage navigation via `st.navigation`/`st.Page` or `pages/`).
- HTTPX client wrapper for API calls with base URL from env, timeouts, and typed
  errors.
- Pandas for tables, Plotly for charts, Folium/PyDeck for simulated map layers.
- `st.session_state` for selected case, operator id, and cached responses; case data
  itself lives in the backend.

```text
app/
    app.py                  # page config, navigation, safety banner
    pages/
        1_Emergency_Control_Center.py
        2_Emergency_Input.py
        3_Patient_Extraction.py
        4_Ambulance_Routing.py
        5_Hospital_Recommendation.py
        6_Evaluation_Dashboard.py
    components/
        banner.py           # persistent simulation disclaimer
        cards.py            # metric cards
        tables.py           # styled tables
        map_view.py         # synthetic route map
        review_controls.py  # approve/reject form
    utils/
        clients.py          # API client interface + HTTPX implementation
        session.py          # session-state helpers only
        formatting.py       # numbers, timestamps, null display
```

## 3. Global UX Rules

- Persistent banner on every page: "Academic simulation only. Synthetic data. Not
  for real emergencies. Human review required."
- Show `unknown`/`null` explicitly as "Unknown" (never blank or guessed).
- Show flags and exclusion reasons.
- Show loading, empty, and error states; API errors display safe messages and
  correlation id.
- No page may set case status to approved/rejected except by calling review
  endpoints.
- No mock/illustrative metrics in the full dashboard; if evaluation artifacts are
  absent, show "Not yet measured".
- All operator edits are sent to the API and reflected in audit history.

## 4. Page Specifications

### 4.1 Emergency Control Center

- **Purpose:** Overview of simulated operations.
- **Data:** `GET /api/emergency/{case_id}` for selected case; recent cases (proposal:
  `GET /api/emergency?limit=...` if added later, or session-selected case history);
  `GET /api/ambulances`; `GET /api/hospitals`.
- **Widgets:** metric cards (total cases in session, pending review, available
  ambulances, open hospitals, latest flags); Plotly charts (case status distribution,
  ambulance status); recent activity table; case status badge.
- **States:** no cases yet -> guidance to page 2; API down -> error banner.
- **Acceptance:** all numbers trace to API responses, not hardcoded.

### 4.2 Emergency Input and Audio Processing

- **Purpose:** Create a case from Bangla text or audio.
- **Data:** `POST /api/emergency/text`, `POST /api/emergency/audio`.
- **Widgets:** text area with example; audio uploader with type/size hints; submit
  buttons; processing spinner; transcript display; **editable transcript** form
  (`POST /api/emergency/{id}/transcript`); processing status; research disclaimer.
- **Validation UX:** disable submit on empty text; show upload errors; never auto
  send a request on rerun.
- **Acceptance:** creates case, stores case_id in session, navigates/hints to page 3;
  edited transcript triggers re-extraction and shows diff/audit note.

### 4.3 Patient Information Extraction

- **Purpose:** Review and correct structured fields.
- **Data:** case detail; `PUT /api/emergency/{id}/fields`.
- **Widgets:** form for `location_text`, `location_node_id` (select from server
  provided nodes or validated alias), `reported_symptoms` (multiselect from allowed
  vocabulary), `age_years` (nullable number), `consciousness` (enum including
  `unknown`), `breathing` (enum including `unknown`); missing-fields list; extraction
  method/confidence (labelled as model-reported, not calibrated); conflict flags;
  save button; operator id field.
- **States:** loading; 404; invalid values show API validation errors.
- **Acceptance:** unknowns stay unknown; save sends operator correction and creates
  audit event; closed cases are read-only.

### 4.4 Ambulance Routing and Optimization

- **Purpose:** Show simulated ambulance selection and route comparison.
- **Data:** case detail / recommendation; `GET /api/ambulances`; route results from
  backend (A* and Dijkstra).
- **Widgets:** ambulance table with status coloring; excluded list with reasons;
  selected ambulance card; simulated graph map with route polyline and nodes; A* vs
  Dijkstra comparison table (cost, explored nodes, runtime); ETA; no-path message.
- **Important:** do not label illustrative ETA as real; map is synthetic nodes only.
- **Acceptance:** unavailable units visible but never selected; metrics are API values.

### 4.5 Hospital Recommendation

- **Purpose:** Show eligibility, ranking, and human decision.
- **Data:** recommendation; `GET /api/hospitals`; review endpoints.
- **Widgets:** hospital table (status, ED active, free beds, facilities); eligible
  ranked list with estimated route cost and explanation; excluded list with reasons;
  recommendation explanation with citations; flags; approve/reject form with reviewer
  and notes; status badge.
- **Acceptance:** approve/reject calls API and updates state; UI never computes
  eligibility itself; duplicate decision shows API conflict; after decision form is
  disabled.

### 4.6 AI Evaluation Dashboard

- **Purpose:** Show measured evaluation results.
- **Data:** `GET /api/evaluation/summary`; artifacts produced by the evaluation
  runner only.
- **Widgets:** WER chart + table; extraction precision/recall/F1 per field/class; RAG
  Precision@K/Recall@K + source attribution; tool-call accuracy and invalid rate;
  A* vs Dijkstra cost/explored/runtime; p50/p95 latency; safety failure counts.
- **Empty state:** "Not yet measured" for every metric group when artifacts are
  absent. Never show demo numbers.
- **Acceptance:** every displayed number comes from the summary payload and includes
  run id/date/config/sample size.

## 5. API Client (`app/utils/clients.py`)

```python
class TriageAPI(Protocol):
    def post_text(self, text: str, operator_id: str) -> dict: ...
    def post_audio(self, file_bytes: bytes, filename: str, ...) -> dict: ...
    def get_case(self, case_id: str) -> dict: ...
    def list_ambulances(self, status: str | None = None) -> dict: ...
    def list_hospitals(self) -> dict: ...
    def post_recommendation(self, case_id: str) -> dict: ...
    def approve(self, case_id: str, reviewer: str, notes: str | None) -> dict: ...
    def reject(self, case_id: str, reviewer: str, notes: str | None) -> dict: ...
    def audit_logs(self, case_id: str) -> dict: ...
    def evaluation_summary(self) -> dict: ...
```

- HTTPX implementation reads `API_BASE_URL` from env (default
  `http://127.0.0.1:8000`), with connect/read timeouts.
- Raises typed `APIError(status, code, message, correlation_id)`.
- A fake client for UI tests returns deterministic responses without a server.

## 6. Error, Loading and Empty States

| State | Behaviour |
|---|---|
| Loading | `st.spinner`, disabled submit, no stale partial data shown as final |
| API unreachable | banner with retry; do not fall back to CSV/mock data in full app |
| 404 case | message + button to create case |
| 404/409 review | show API message; refresh case |
| Validation 422 | field-level messages |
| No evaluation artifacts | "Not yet measured" |
| No eligible resource | explicit none + reasons |

## 7. Session State

Store only: `operator_id`, `current_case_id`, maybe cached last response with
timestamp. Do not store secrets. Resolve case id from query params if possible so
refresh keeps context. Clear case id when a new case is created.

## 8. Testing and Manual QA

- Unit-test pure formatting/helper functions.
- UI smoke tests (optional `streamlit.testing.v1.AppTest` or manual checklist):
  pages render with fake client; empty states; error states; approval flow calls the
  right API method.
- Manual walkthrough script:
  1. Start backend with seeded synthetic data and fake or real adapters.
  2. Open page 2, submit Bangla text, verify case id and transcript page.
  3. Page 3: confirm unknown fields visible; correct a field; save.
  4. Page 4: verify ambulance selection excludes busy/offline; compare algorithms.
  5. Page 5: verify excluded hospitals reasons; approve; verify status and audit.
  6. Page 6: verify empty state before evaluation run, measured values after.
- Accessibility/UX check: labels on inputs, readable colors, no color-only meaning.

## 9. Relationship to `visual-mvp/`

`visual-mvp/` remains a self-contained Stage 1 demonstration and is not wired to the
API. Do not "upgrade" it silently into a fake full system. If it is later merged, its
illustrative evaluation page must be replaced with API-backed measured data and its
simulated routing labeled accordingly.
