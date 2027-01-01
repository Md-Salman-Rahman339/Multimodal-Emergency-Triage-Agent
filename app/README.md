# Full-System Streamlit Frontend (`app/`)

> **Academic simulation only. Synthetic data. Not for real emergencies. Human
> review required.** This dashboard is not a medical device and must not be used
> for real dispatch, diagnosis, treatment, or real patient data.

Member 4 full-system frontend for the Multimodal Emergency Triage Agent. It calls
the FastAPI backend over HTTP only and never reads CSV datasets directly, imports
database/model modules, or displays fabricated evaluation metrics. The separate
`visual-mvp/` Stage 1 prototype is intentionally not used by `app/`.

## 1. Architecture

```text
app/
    app.py                 # entry point: page config, env validation, sidebar,
                           # st.navigation over six pages, persistent safety banner
    config.py              # validated FrontendConfig (API_BASE_URL, MAX_UPLOAD_MB)
    pages/
        1_Emergency_Control_Center.py
        2_Emergency_Input.py
        3_Patient_Extraction.py
        4_Ambulance_Routing.py
        5_Hospital_Recommendation.py
        6_Evaluation_Dashboard.py
    components/
        banner.py          # safety banner, safe API errors, loading/empty/read-only
        cards.py           # metric cards, status badges, flags, missing fields
        tables.py          # pandas tables + audit log table
        map_view.py        # synthetic route node-sequence schematic (no fake map)
        review_controls.py # human approve/reject form + terminal read-only rules
    utils/
        clients.py         # TriageAPI protocol + HttpxTriageAPI + APIError + factory
        session.py         # operator/case/session-history state helpers only
        formatting.py      # unknown-aware formatting, UTC timestamps, labels
        constants.py       # safety text, vocabularies, status labels, audio limits
        runtime.py         # config + injectable API client provider
        charts.py          # Plotly chart builders
        page_context.py    # selected-case/query-string synchronization
        control_center.py  # control center aggregation helpers
        input_views.py     # text/audio/transcript validation helpers
        fields.py          # patient field forms, diffs, validation
        routing_views.py   # route comparison / ambulance display helpers
        hospital_views.py  # hospital ranking/exclusion/citation display helpers
        evaluation_views.py# measured-only evaluation summary parsing
```

Full design and page specifications: [`docs/16_FRONTEND_DESIGN.md`](../docs/16_FRONTEND_DESIGN.md).
Inspection notes: [`docs/m4_frontend_inspection.md`](../docs/m4_frontend_inspection.md).
Implementation plan: [`docs/m4_frontend_plan.md`](../docs/m4_frontend_plan.md).

## 2. Requirements and Environment Variables

Install project and UI extras from repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,ui,eval]"
Copy-Item .env.example .env
```

Frontend-relevant environment variables:

| Variable | Default | Notes |
|---|---|---|
| `API_BASE_URL` | `http://127.0.0.1:8000` | Must be `http` or `https` with a host; no credentials, query, or fragment. Trailing slash is stripped. |
| `MAX_UPLOAD_MB` | `25` | Integer `1`-`100`; used for upload hint/validation and must match backend setting. |

Backend-only secrets (`LLM_API_KEY`, `API_KEY`, etc.) are never read or stored by
the frontend. The HTTPX client uses fixed timeouts: 5 s connect, 30 s read.

## 3. Startup Instructions

Backend (from repository root):

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m uvicorn triage.api.main:app --reload --port 8000
```

Frontend:

```powershell
$env:API_BASE_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe -m streamlit run app/app.py
```

The module-level backend app now wires the real text runtime (auto-seeded synthetic
fixtures, regex/hybrid extraction, FAISS protocol retrieval, A*/Dijkstra routing,
ambulance/hospital services, deterministic safety, guarded audit/review and SQLite
persistence). Submitting Bangla/Banglish text creates a pending-review case with
stored citations, hospital rankings and routes. Audio/ASR wiring is deliberately
deferred: audio cases record `asr_failed` with explicit unknown fields and never
claim a transcript. Missing/invalid backend dependencies still render the safe API
error with correlation ID; no mock data fallback exists.

To populate the evaluation dashboard with real synthetic measurements:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\run_evaluation.py --system --run-id dev-system
```

This writes `experiments/dev-system/metrics.json`, which `GET /api/evaluation/summary`
serves to the Evaluation Dashboard.

## 4. API Integration Mapping

All requests go through `HttpxTriageAPI` in `app/utils/clients.py`. Backend error
envelopes `{"error":{"code","message","details","correlation_id"}}` are mapped
into typed `APIError` objects. Timeouts/connection failures become safe
`timeout`/`network_error` errors with `status_code=0`.

| Client method | Endpoint | Page(s) |
|---|---|---|
| `post_text` | `POST /api/emergency/text` | Emergency Input |
| `post_audio` | `POST /api/emergency/audio` (multipart `file`, `operator_id`, `language`) | Emergency Input |
| `get_case` | `GET /api/emergency/{case_id}` | Control Center, Input, Extraction, Routing, Hospital |
| `update_transcript` | `POST /api/emergency/{case_id}/transcript` | Emergency Input |
| `update_fields` | `PUT /api/emergency/{case_id}/fields` | Patient Extraction |
| `list_ambulances` | `GET /api/ambulances` | Control Center, Ambulance Routing |
| `list_hospitals` | `GET /api/hospitals` | Control Center, Hospital Recommendation |
| `post_recommendation` | `POST /api/recommendations` | Hospital Recommendation |
| `approve` | `POST /api/reviews/{case_id}/approve` | Hospital Recommendation |
| `reject` | `POST /api/reviews/{case_id}/reject` | Hospital Recommendation |
| `audit_logs` | `GET /api/audit-logs` | Client coverage; audit tables read detail events |
| `evaluation_summary` | `GET /api/evaluation/summary` | AI Evaluation Dashboard |
| `health` | `GET /api/health` | Client/diagnostics coverage |

Client-side validation mirrors documented limits but never replaces backend
validation. Case IDs are URL-encoded; audio filenames are reduced to basenames;
content types come from the allowlisted suffix map.

## 5. Security Considerations

- Frontend code uses only the standard library plus `httpx`, `streamlit`,
  `plotly`, and `pandas`. Static tests enforce absence of `subprocess`,
  `eval`, `exec`, `compile`, `os.system`, `shell=True`, SQLite, `triage` backend
  imports, `requests`, CSV loading, and `unsafe_allow_html=True`.
- Only the validated `API_BASE_URL` is contacted; no arbitrary URLs or external
  map tiles are used.
- No secrets are read or stored; session state contains only operator ID,
  current case ID, bounded session-recent API summaries, and the API client.
- Markdown rendering is used without raw HTML; API errors display backend safe
  messages, field details, and correlation IDs, never raw response bodies or
  stack traces.
- Only review endpoints can approve/reject. Terminal cases are read-only in the
  UI, and the backend enforces the same rules.
- Evaluation metrics are shown only from `GET /api/evaluation/summary`; absent
  artifacts show "Not yet measured" for every metric group.

## 6. Testing Instructions

From repository root:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check app tests/frontend tests/integration/test_frontend_api.py
.\.venv\Scripts\python.exe -m mypy
```

- `tests/frontend/` contains offline HTTPX mock-transport client tests, pure
  helper tests, and Streamlit `AppTest` page/flow tests using
  `tests/frontend/frontend_fakes.py` (`FakeTriageAPI`, tests only).
- `tests/integration/test_frontend_api.py` runs the real `HttpxTriageAPI` against
  the FastAPI test app in-process (no network) for text/audio intake, transcript
  and field edits, approve/reject, conflicts, validation errors, 503 state, and
  measured evaluation artifact loading.
- `AppTest` tests require optional `ui` extras (`streamlit`, `plotly`, `pandas`);
  they are skipped automatically if those packages are unavailable.
- Full verification at implementation time: **603 passed** offline (backend,
  frontend, real-runtime and evaluation-runner tests), `ruff check .` passed,
  `mypy` passed (69 source files). Full-repository `ruff format --check .` has one
  pre-existing unrelated baseline failure in `docs/member_2_task_left.md`; all
  frontend/test/source files are formatted.

## 7. Known Limitations

- No backend case-list endpoint exists; Control Center session history comes only
  from API responses seen in the current browser session (case ID persists via
  query string for refresh).
- `GET /api/emergency/{case_id}` does not return the full original ambulance or
  hospital recommendation objects (including complete exclusion lists); pages
  render stored routes, hospital entries, sources, review, and audit data.
- No road-node coordinate or location-node listing endpoint exists; routing uses
  a clearly labelled synthetic node-sequence schematic and location node IDs are
  free-text inputs.
- Evaluation artifact schema is open; known key prefixes map to the documented
  metric groups and unmatched keys appear as "Other measured metrics". Run
  `scripts/run_evaluation.py --system` to produce measured synthetic metrics;
  WER/tool-call groups remain "Not yet measured" while audio is deferred.
- Audio/ASR runtime wiring is deferred; default audio submissions remain pending
  review with explicit `asr_failed` and unknown fields.
- Default runtime uses the deterministic offline `hash` embedder; configure
  `EMBEDDING_BACKEND=e5` and install `sentence-transformers` for multilingual-e5.
  Hybrid LLM extraction activates only with valid `LLM_*` provider/model/key
  settings; otherwise regex extraction is used.
- Backend request authentication (`API_KEY`) is not enforced; local academic
  simulation scope only.
- Streamlit versions newer than the declared minimum may emit a non-failing
  `use_container_width` deprecation warning.

## 8. Manual QA Checklist

1. Start backend and frontend with commands in section 3.
2. Verify the safety banner and sidebar API URL/operator ID on all six pages.
3. Control Center: check empty-session guidance, resource metrics, and safe error
   with the backend stopped.
4. Emergency Input: submit Bangla/Banglish text; verify case ID, status, and
   transcript section. Upload WAV/MP3; verify transcript/ASR metadata; verify bad
   type/oversized upload errors. Edit and save transcript; verify updated note.
5. Patient Extraction: verify missing fields/flags, age-unknown preservation,
   save a correction, verify success and updated missing fields; verify terminal
   case read-only state.
6. Ambulance Routing: verify all simulated ambulances with status, backend
   selection marker, A*/Dijkstra table, synthetic schematic, no-path/no-routes
   states.
7. Hospital Recommendation: verify eligible/excluded lists with reasons,
   citations, recompute for pending case, approve and reject flows, duplicate
   conflict message, and read-only terminal state.
8. Evaluation Dashboard: verify "Not yet measured" for every group without
   artifacts and only measured values/metadata after a real metrics artifact
   exists.
9. Stop backend (or force 503) and verify every page shows a safe error with
   correlation ID and no mock/CSV fallback.
