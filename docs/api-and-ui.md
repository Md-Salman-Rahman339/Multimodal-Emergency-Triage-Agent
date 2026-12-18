# Proposed API and Dashboard

**Status:** design only. There are no FastAPI routes or runnable Streamlit pages in the current repository. Paths and schemas below are proposed contracts; they are not live endpoints or example production responses.

## Contract Conventions

Use Pydantic request/response models from a transport layer that maps into domain contracts. Return JSON with a stable error envelope such as `{"error":{"code":"VALIDATION_ERROR","message":"...","request_id":"..."}}`; never expose stack traces, secrets, prompts, or raw provider errors. Enforce request/body limits, timeouts, content-type validation, and an allowlist for uploads. Authentication/access control is TBD and must be designed before any non-local deployment. These proposed endpoints are not clinical advice.

Proposed shared models:

```text
PatientFields:
  location: string | null
  age_years: integer | null
  reported_symptoms: list[string]
  consciousness: enum | null
  breathing_status: enum | null
  missing_fields: list[string]

EmergencySubmission:
  text: string
  synthetic_case: true

RecommendationDraft:
  case_id: string
  fields: PatientFields
  ambulance_options: list[ResourceOption]
  hospital_options: list[ResourceOption]
  supporting_sources: list[SourceRef]
  warnings: list[string]
  review_status: pending | approved | rejected
```

All field values are estimates from reported text and must not be phrased as verified clinical facts. Unknowns remain null.

## Proposed Endpoints

| Method and path | Purpose/input | Planned output | Validation and errors | Internal owner |
|---|---|---|---|---|
| `POST /api/emergency/text` | Accept `EmergencySubmission` | Case ID, validated fields, missing fields, pending review status | Nonempty bounded text; `400` malformed, `422` schema error, `503` dependency unavailable | API -> case orchestrator -> NLP/tools/storage |
| `POST /api/emergency/audio` | Multipart audio upload | Case ID, transcript, transcription metadata, pending state | MIME/signature, extension, size/duration and safe temp file; `413` too large, `415` unsupported, `422` invalid media, `503` ASR unavailable | API -> speech adapter -> case orchestrator |
| `GET /api/emergency/{case_id}` | Retrieve case by ID | Case state, fields, recommendation/review summary | ID format; `404` unknown, access control required | API -> storage repository |
| `GET /api/ambulances` | Inspect synthetic resources | Resource records with availability and node labels | Return simulation-only records; do not expose live location | API -> resource provider |
| `GET /api/hospitals` | Inspect synthetic facilities | Capacity/ED/facility status and synthetic labels | Validate nonnegative capacity and constrained fields | API -> resource provider |
| `POST /api/recommendations` | Request a draft for an existing case (`case_id`, optional constraints) | Ranked valid options, route costs, reasons, sources, warnings, pending human review | Case exists; never accept caller-supplied route truth; `404`, `409` invalid state, `422` invalid request, `503` tool failure | API -> constrained orchestrator -> routing/filter/safety |
| `POST /api/reviews/{case_id}/approve` | Operator approval with reviewer label and optional note/reason | Updated review state and audit ID | Case has pending draft; reviewer authorization; idempotency policy; `404`, `409`, `422` | API -> review service -> audit repository |
| `POST /api/reviews/{case_id}/reject` | Operator rejection with reason code | Rejected state and audit ID | Require reason code; no automatic retry as approval; `404`, `409`, `422` | API -> review service -> audit repository |
| `GET /api/audit-logs` | Query audit events by case/time/page | Minimal redacted records | Pagination bounds and access control; `400` invalid filters, `401/403` unauthorized | API -> audit repository |
| `GET /api/evaluation/summary` | Read measured evaluation summary | Metric values with dataset/model/config metadata, or explicit empty/unavailable status | Do not fill missing metrics with illustrative performance; `503` if runner unavailable | API -> evaluation service |

Recommended shared error mapping: `400` malformed request, `401/403` authentication/authorization failure, `404` unknown record, `409` state conflict, `413` payload too large, `415` unsupported media, `422` validation failure, `429` rate limit if enabled, `500` safe generic internal error, `503` dependency unavailable/timeout. Exact mapping and auth are TBD. Require correlation/request IDs and redact logs.

## Six Proposed Streamlit Pages

The theme request is dark professional; this is a design direction only, not a current UI. Use mock data clearly labeled as synthetic only after a fixture generator exists. Until measured data exists, charts use an explicit empty state (“No evaluation run recorded”), not illustrative scores presented as actual results.

1. **Emergency Control Center:** totals for simulated ambulances, available ambulances, hospitals, and cases; recent synthetic cases, case/review status, activity log, and persistent academic-simulation warning. Empty state when no seed fixture is loaded.
2. **Emergency Input and Audio Processing:** Bangla/Banglish text form and bounded audio uploader; show upload/processing/transcription states and explicit failure; display editable transcript and require operator confirmation before analysis.
3. **Patient Information Extraction:** location, age, reported symptoms, consciousness, breathing, unknown/missing values, and confidence only when defined; allow operator corrections; preserve original and corrected values separately for audit.
4. **Ambulance Routing and Optimization:** synthetic graph/resources, selected eligible ambulance, A* and Dijkstra routes/costs, explored-node comparison, exclusions; a map via Folium/PyDeck is optional and not in dependencies. A graph/table fallback must work without geographic basemap.
5. **Hospital Recommendation:** synthetic name, capacity, ED state, required simulated facilities, eligibility/exclusion reasons, route ETA, and ranking objective. Only eligible, reachable hospitals can rank.
6. **AI Evaluation Dashboard:** WER, entity precision/recall/F1, synthetic-label agreement and under-triage, tool-call accuracy, route cost, explored nodes, p50/p95 latency, safety failures. Show dataset/model/config/date and empty state until actual run artifacts exist.

## UI-to-API Journey

Operator selects text or audio, submits to the API, inspects/corrects transcript and extracted fields, sees sources and deterministic tool results, reviews warnings and eligible simulated resources, then approves/rejects the draft. The API persists the state transition and audit event. Any API/ASR/LLM/storage failure is visible as a safe error and does not silently produce an approved recommendation. Session state may support navigation but is not the system of record.