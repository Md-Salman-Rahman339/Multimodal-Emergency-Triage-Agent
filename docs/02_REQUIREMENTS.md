# 02 - Requirements

## 1. Purpose

This document defines the functional and non-functional requirements of the full
Multimodal Emergency Triage Agent. Requirements describe intended behaviour. They do
not imply implementation. Implementation status is tracked in
[project-status.md](project-status.md).

## 2. Stakeholders and Users

| Stakeholder | Interest |
|---|---|
| Student team (4 members) | Build, test, document and demonstrate modules |
| Project supervisor | Verify academic depth, rigor, and safety boundaries |
| Evaluator / examiner | Assess architecture, algorithms, evaluation and viva |
| Simulated operator | Enters synthetic case, reviews extracted fields, approves/rejects |
| External reader | Understand scope and limitations of the academic simulation |

## 3. Functional Requirements

### FR-01 Text intake

- **Description:** Accept a Bangla or Banglish emergency description as text.
- **Input:** `text` string, bounded length (proposal: 1-2000 characters).
- **Processing:** Validate encoding and length; treat content as untrusted data.
- **Output:** accepted case record with generated `case_id`, or typed validation error.
- **Priority:** Must.

### FR-02 Audio intake

- **Description:** Accept an emergency audio upload as alternative input.
- **Input:** audio file (WAV/MP3), bounded size (proposal: <= 25 MB), bounded duration.
- **Processing:** Validate media type, size and duration; store temporary file safely.
- **Output:** accepted audio reference or typed error.
- **Priority:** Must.

### FR-03 Speech transcription

- **Description:** Transcribe Bangla audio with a pretrained ASR model.
- **Input:** validated audio file, optional language hint (`bn`).
- **Processing:** Preprocess audio (resample, mono), invoke injected faster-whisper
  adapter, return transcript plus metadata (model, language, duration, runtime).
- **Output:** transcript text, optional word timestamps, explicit failure.
- **Priority:** Must.

### FR-04 Structured field extraction

- **Description:** Extract emergency fields from Bangla/Banglish text.
- **Fields:** `location`, `reported_symptoms` (list), `age_years` (int or null),
  `consciousness` (enum or unknown), `breathing` (enum or unknown).
- **Processing:** deterministic regex/keyword baseline plus structured LLM extraction
  (provider configurable); Pydantic validation.
- **Output:** validated structured fields and per-field provenance/confidence as
  available.
- **Priority:** Must.

### FR-05 Missing-information detection

- **Description:** Identify fields absent from input.
- **Processing:** compare extracted fields against required-for-workflow list.
- **Output:** explicit `missing_fields` list; never infer or fabricate.
- **Priority:** Must.

### FR-06 Protocol retrieval (RAG)

- **Description:** Retrieve relevant approved protocol excerpts.
- **Input:** query derived from validated fields and/or transcript.
- **Processing:** embed query with multilingual-e5-base; search FAISS index built from
  chunked approved corpus; return top-K chunks.
- **Output:** ranked chunks with `doc_id`, `chunk_id`, title, source, similarity score.
- **Priority:** Must.

### FR-07 Route calculation

- **Description:** Compute shortest simulated route between two graph nodes.
- **Input:** graph, origin node, destination node, edge weight model.
- **Processing:** custom A* with admissible heuristic and Dijkstra baseline; NetworkX
  used only in verification tests.
- **Output:** path node list, total cost/duration, explored node count, runtime, or
  explicit no-path result.
- **Priority:** Must.

### FR-08 Ambulance filtering and route selection

- **Description:** Select an eligible simulated ambulance.
- **Input:** validated location node, ambulance dataset.
- **Processing:** filter `status == available` and operational constraints first;
  compute route for each eligible ambulance; select lowest route cost/ETA.
- **Output:** selected ambulance, route, ETA, excluded ambulances with reasons.
- **Priority:** Must.

### FR-09 Hospital eligibility and recommendation

- **Description:** Filter and rank simulated hospitals.
- **Input:** case fields, hospital dataset, origin location.
- **Processing:** deterministic filter (active ED, capacity > 0, required simulated
  facilities, valid reachable route), then rank by simulated route cost.
- **Output:** ranked eligible hospitals with estimated cost, reasons, excluded
  hospitals with reasons.
- **Priority:** Must.

### FR-10 Recommendation composition

- **Description:** Produce a structured draft recommendation.
- **Input:** validated fields, retrieved sources, tool results.
- **Processing:** agent composes explanation using only validated inputs and tool
  outputs; citations included; no independent resource selection.
- **Output:** structured draft with reasons, uncertainty notes, sources.
- **Priority:** Must.

### FR-11 Human review gate

- **Description:** Require explicit human approval or rejection.
- **Input:** draft recommendation and case state.
- **Processing:** state machine `pending_review -> approved | rejected`; operator may
  correct transcript/fields before review.
- **Output:** review record with reviewer id, timestamp, decision, notes.
- **Priority:** Must.

### FR-12 Audit logging

- **Description:** Persist ordered audit events for case lifecycle.
- **Input:** case id, event type, payload, actor, timestamp, correlation id.
- **Processing:** store redacted minimal events via storage interface.
- **Output:** audit event IDs/queryable log.
- **Priority:** Must.

### FR-13 Evaluation harness

- **Description:** Compute defined metrics on held-out synthetic data.
- **Input:** predictions and gold labels from a fixed split, fixed config.
- **Processing:** compute WER, precision/recall/F1, Retrieval@K, route comparison,
  tool-call accuracy, latency percentiles, safety failures.
- **Output:** reproducible summary artifacts or explicit empty state when unavailable.
- **Priority:** Must.

### FR-14 Dashboard

- **Description:** Provide six operator pages.
- **Pages:** Emergency Control Center; Emergency Input and Audio Processing; Patient
  Information Extraction; Ambulance Routing and Optimization; Hospital Recommendation;
  AI Evaluation Dashboard.
- **Priority:** Must.

### FR-15 Editable transcript and fields

- **Description:** Operator can correct ASR transcript and extracted fields before
  recommendation. Corrections are stored as review events, not silently overwritten.
- **Priority:** Must.

## 4. Non-Functional Requirements

| ID | Requirement | Target / Verification |
|---|---|---|
| NFR-01 | Safety fail-closed | Invalid contracts, unknown review state, missing tool output must not produce approval; tests for each failure |
| NFR-02 | Determinism | Same graph/input/config gives identical route and filter output; seeded fixtures |
| NFR-03 | Reproducibility | Synthetic data, model IDs, config, seeds and hardware recorded for evaluation |
| NFR-04 | Modularity | Domain/algorithm modules import no FastAPI, Streamlit, network or DB code; import-boundary review |
| NFR-05 | Testability | External services injected and mocked in offline tests; CI runs offline |
| NFR-06 | Security | No secrets in Git; parameterized SQL; upload limits; caller input never treated as instructions |
| NFR-07 | Explainability | Each recommendation field traceable to input, tool output, or source citation |
| NFR-08 | Performance | Measure p50/p95 latency on fixed workload before any threshold is set; no target claimed yet |
| NFR-09 | Usability | Unknown/missing fields and simulation disclaimer visible on every page |
| NFR-10 | Maintainability | Python 3.11, type hints, Ruff, MyPy strict for `src/triage`, pytest |
| NFR-11 | Portability | Runs locally on Windows 10/11 with Python 3.11 (primary team environment) |
| NFR-12 | Academic integrity | No fabricated metrics or claims; all results tied to executable artifacts |

## 5. Constraints

- Academic simulation only; synthetic data only.
- No live GPS, traffic, hospital systems, or emergency service integration.
- Team has four members; work is split into four balanced work packages.
- Local-first deployment; no Docker/Kubernetes/PostgreSQL/React unless a documented
  technical reason emerges.
- LLM provider must remain configurable and replaceable behind an interface.
- Pretrained ASR only; no training Whisper from scratch.

## 6. Use Cases

### UC-01 Process text emergency

Actor: operator. Precondition: backend running, synthetic datasets seeded.

1. Operator enters Bangla text and submits.
2. Backend creates case, validates input.
3. Extraction produces fields and missing list.
4. Retrieval returns protocol sources.
5. Tools filter resources and compute routes.
6. Agent composes draft; safety rules attach flags.
7. Case enters `pending_review`.
8. Operator reviews and approves or rejects.
9. Audit events are recorded.

### UC-02 Process audio emergency

Same as UC-01, with audio upload, ASR transcription, and editable transcript before
extraction.

### UC-03 Compare routing algorithms

Evaluator runs A* and Dijkstra on the same graph pairs; system records route cost,
explored nodes, runtime; differences are analysed.

### UC-04 Inspect evaluation

Evaluator opens AI Evaluation Dashboard; if artifacts exist, measured metrics are
shown with configuration; otherwise an explicit "not yet measured" empty state.

## 7. Acceptance Criteria by Module

| Module | Acceptance criteria |
|---|---|
| Backend | OpenAPI docs list endpoints; requests validate; errors are typed; CRUD/repo tests pass |
| ASR | Golden audio fixture transcribes; WER script runs; invalid upload rejected |
| NLP | Unknowns preserved; values only from text; regex and LLM paths share output schema tests |
| RAG | Index builds deterministically from corpus; top-K returns source metadata; retrieval metrics computed |
| Algorithms | A* equals optimal cost from Dijkstra/NetworkX on admissible heuristic; explored nodes reported; no-path handled |
| Resources | Unavailable ambulances/excluded hospitals never recommended; reasons emitted |
| Agent/Safety | Agent only selects tool-returned resources; invalid tool args rejected; approval required; prompt-injection tests pass |
| Frontend | Six pages render empty/loading/error states; approval via API; no mock metrics shown as measured |
| Evaluation | Every reported metric maps to script, config, split and raw artifact |

## 8. Traceability Matrix (Summary)

| Requirement | Primary owner | Primary phase |
|---|---|---|
| FR-01, FR-02, FR-11, FR-12 | Member 1 | 3-5, 8 |
| FR-03, FR-04, FR-05 | Member 2 | 4 |
| FR-06, FR-10 | Member 3 | 5, 7 |
| FR-07, FR-08, FR-09 | Member 4 | 6 |
| FR-13 | Member 4 with all | 9 |
| FR-14, FR-15 | Member 4 with Member 1 | 8 |

## 9. Requirement Change Procedure

Requirement changes are proposed in an issue or PR updating this file, reviewed by at
least one other member (two for shared contracts in `src/triage/core` and `config`),
and reflected in tests and the interface agreement before code changes merge.
