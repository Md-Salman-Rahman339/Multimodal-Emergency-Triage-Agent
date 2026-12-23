# 05 - Development Roadmap

## 1. How to Use This Roadmap

Ten phases describe a learning-and-build sequence. A phase is complete only when its
files exist, tests pass, the listed documentation is updated, and the owner has shown
the artifact to another member. Person-hour estimates are planning ranges for a
four-member team, not deadlines or measured values; add time for learning and
debugging. The existing `visual-mvp/` is a Stage 1 prototype and does not satisfy
the full-system phases below.

Total planning estimate: approximately **340-460 person-hours** across all members
(about 85-115 hours per member over the project).

## 2. Phase Summary

| Phase | Name | Total est. hours | Main owner(s) | Depends on |
|---|---|---:|---|---|
| 1 | Requirement Analysis and System Design | 20-28 | All (M1 lead) | - |
| 2 | Environment and Project Setup | 8-12 | All (M1 lead) | 1 |
| 3 | Dataset and Database Development | 36-48 | M1 + M2/M3/M4 data slices | 2 |
| 4 | ASR and NLP Development | 44-60 | M2 | 3 |
| 5 | RAG and Knowledge Retrieval | 32-44 | M3 | 3 |
| 6 | Graph Algorithms and Resource Recommendation | 40-54 | M4 | 3 |
| 7 | AI Agent and Safety Engineering | 40-56 | M3 (with M1/M2/M4 interfaces) | 4, 5, 6 |
| 8 | Backend and Frontend Integration | 44-60 | M1 + M4 | 4, 5, 6, 7 |
| 9 | Testing, Evaluation and Research Analysis | 36-48 | All (M4 lead) | 8 |
| 10 | Documentation, Deployment and Final Presentation | 30-40 | All | 9 |

## 3. Phase 1 - Requirement Analysis and System Design

- **Objective:** Agree on problem, objectives, scope, requirements, architecture, and
  module contracts before coding.
- **Why:** Prevents four people building incompatible pieces; explicit safety
  boundaries are a core academic requirement.
- **Tasks:** finalize problem statement; objectives; scope/limitations; functional
  and non-functional requirements; layered architecture; UML use case, sequence,
  state and component diagrams; DFD level 0/1; ERD; shared Pydantic contract draft;
  interface agreement.
- **Ownership:** Member 1 leads architecture, ERD, API contract; Member 2 drafts
  extraction schema; Member 3 drafts RAG/agent/tool contracts; Member 4 drafts graph,
  resource, route and dashboard contracts. All review.
- **Prerequisites:** Repository access; supervisor scope confirmation.
- **Technologies:** Mermaid, Markdown, Pydantic, diagrams.net (optional).
- **Expected files:** `docs/01_PROJECT_OVERVIEW.md`, `docs/02_REQUIREMENTS.md`,
  `docs/03_SYSTEM_ARCHITECTURE.md`, `docs/07_DATABASE_DESIGN.md`,
  `docs/INTERFACE_AGREEMENT.md`.
- **Implementation steps:** (1) write one-page problem statement; (2) enumerate use
  cases; (3) derive FR/NFR; (4) draw diagrams; (5) define contract field list with
  types/nullability; (6) hold contract review; (7) record decisions.
- **Inputs/outputs:** supervisor brief and examples in -> versioned docs and
  contract drafts out.
- **Testing:** peer review against requirement traceability; check every diagram
  matches [03_SYSTEM_ARCHITECTURE.md](03_SYSTEM_ARCHITECTURE.md).
- **Documentation:** this phase's docs plus team review notes.
- **Completion criteria:** all four members can explain workflow and boundaries; no
  unresolved contract field.
- **Dependencies:** none.
- **Estimated person-hours:** M1 7-10, M2 4-6, M3 5-7, M4 4-5.

## 4. Phase 2 - Environment and Project Setup

- **Objective:** Reproducible local environment and Git collaboration.
- **Why:** All later work depends on installable project and consistent checks.
- **Tasks:** Python 3.11 venv; install editable package with extras; copy
  `.env.example` to `.env`; verify Ruff/MyPy/pytest; configure VS Code; create
  branches; confirm CI; agree commit convention.
- **Ownership:** Member 1 leads; everyone executes on their machine.
- **Prerequisites:** Phase 1.
- **Technologies:** Python venv, pip, Git, GitHub, Ruff, MyPy, pytest, pre-commit,
  GitHub Actions.
- **Expected files:** `.env` (local, not committed), `.venv/` (ignored), no tracked
  changes except fixes to setup docs.
- **Steps:** `python -m venv .venv`; `.venv\Scripts\Activate.ps1`;
  `python -m pip install -e ".[dev,ui,eval]"`; `Copy-Item .env.example .env`;
  run `ruff check .`, `ruff format --check .`, `mypy`, `pytest`.
- **Inputs/outputs:** clone -> passing checks on four machines.
- **Testing:** all checks pass; `pytest` finds `tests/unit/test_import.py`.
- **Documentation:** update setup notes if commands differ on a machine.
- **Completion:** every member has a green local check run and can push a branch.
- **Dependencies:** Phase 1.
- **Estimated person-hours:** M1 3-4, M2 1-2, M3 2-3, M4 2-3.

## 5. Phase 3 - Dataset and Database Development

- **Objective:** Synthetic datasets, SQLite schema, fixtures and splits.
- **Why:** Every AI module and evaluation needs deterministic, synthetic, leakage-free
  data; persistence needs a schema.
- **Tasks:** generate ~200 Bangla/Banglish text scenarios across seven categories;
  30-50 synthetic audio clips (TTS or synthetic recordings) with transcripts; 5-10
  ambulances; 3-5 hospitals with facilities; synthetic road graph nodes/edges and
  coordinates; approved protocol corpus; SQLite DDL and seed script; validation and
  split by template family; label review.
- **Ownership:** Member 1 owns DB schema, seed script, scenario/resource validation;
  Member 2 owns text/audio generation and labels; Member 3 owns protocol corpus and
  provenance; Member 4 owns road graph and resource data.
- **Prerequisites:** Phase 2; contracts from Phase 1.
- **Technologies:** Python, Pandas, CSV, JSON, SQLite, optional TTS tool for audio.
- **Expected files:** `data/scenarios/*.jsonl`, `data/audio/` (gitignored audio +
  tracked manifest), `data/graph/nodes.csv`, `data/graph/edges.csv`,
  `data/graph/ambulances.csv`, `data/graph/hospitals.csv`,
  `data/graph/hospital_facilities.csv`, `data/protocols/*.md`,
  `scripts/generate_scenarios.py`, `scripts/seed_db.py`,
  `src/triage/storage/schema.sql`.
- **Steps:** define JSONL schema -> write generator with fixed seed -> generate ->
  review samples -> create split file -> define DDL with FKs -> seed -> test
  constraints.
- **Inputs/outputs:** schema definitions -> validated synthetic files and seeded DB.
- **Testing:** duplicate/leakage checks between dev and held-out; FK and enum
  constraints; no real personal data; deterministic regeneration with same seed.
- **Documentation:** `docs/08_DATASET_DESIGN.md`, `docs/07_DATABASE_DESIGN.md`.
- **Completion:** fresh clone can run generator + seed and reproduce identical
  fixtures; held-out split frozen and hash recorded.
- **Dependencies:** Phase 2.
- **Estimated person-hours:** M1 14-18, M2 10-14, M3 6-8, M4 6-8.

## 6. Phase 4 - ASR and NLP Development

- **Objective:** Bangla audio-to-text and text-to-structured-fields pipelines.
- **Why:** Multimodal intake and reliable field extraction are core contributions.
- **Tasks:** audio preprocessing; faster-whisper adapter with config; transcription
  CLI/service; text normalization (unicode, Banglish digits, whitespace); regex
  baseline; LLM structured extraction; Pydantic validation; WER and extraction
  metrics; error analysis.
- **Ownership:** Member 2.
- **Prerequisites:** Phase 3 text/audio data; shared contracts.
- **Technologies:** faster-whisper, ffmpeg/PyAV (if available), Pydantic, LLM API via
  injected adapter, JiWER, scikit-learn, pytest.
- **Expected files:** `src/triage/speech/audio.py`,
  `src/triage/speech/whisper_adapter.py`, `src/triage/nlp/normalize.py`,
  `src/triage/nlp/regex_extractor.py`, `src/triage/nlp/extractor.py`,
  `src/triage/llm/client.py`, `src/triage/evaluation/asr_metrics.py`,
  `src/triage/evaluation/extraction_metrics.py`, `tests/unit/test_asr.py`,
  `tests/unit/test_extraction.py`.
- **Steps:** define `PatientFields` -> implement normalization with unit tests ->
  regex baseline -> fake LLM tests -> real adapter behind interface -> run on dev
  split -> error review.
- **Inputs/outputs:** text/audio fixtures -> validated `PatientFields` + metrics.
- **Testing:** golden transcript; unknown preservation; Banglish cases; malformed
  LLM JSON rejected; WER on fixed fixture; no network in default tests.
- **Documentation:** `docs/09_ASR_IMPLEMENTATION.md`, `docs/10_NLP_EXTRACTION.md`.
- **Completion:** module imports offline; dev metrics computed by script; errors
  categorized.
- **Dependencies:** Phase 3 contracts and data.
- **Estimated person-hours:** M2 44-60; others review/integrate 2-4 each.

## 7. Phase 5 - RAG and Knowledge Retrieval

- **Objective:** Source-grounded protocol retrieval.
- **Why:** Provides reference material for operator context and enables RAG vs.
  LLM-only comparison.
- **Tasks:** curate/approve corpus with provenance; chunk with metadata; embed with
  multilingual-e5-base (`query:`/`passage:`); build FAISS index; retriever with
  top-K and scores; retrieval evaluation; baseline comparison.
- **Ownership:** Member 3.
- **Prerequisites:** Phase 3 protocol corpus; embedding model available.
- **Technologies:** Sentence Transformers, multilingual-e5-base, FAISS, NumPy,
  Pandas, pytest.
- **Expected files:** `src/triage/rag/chunker.py`, `src/triage/rag/embedder.py`,
  `src/triage/rag/faiss_store.py`, `src/triage/rag/retriever.py`,
  `src/triage/evaluation/retrieval_metrics.py`, `scripts/build_index.py`,
  `tests/unit/test_rag.py`.
- **Steps:** chunk corpus -> inspect chunks -> embed -> build index with doc/chunk
  arrays -> save/load -> query tests -> evaluation script.
- **Inputs/outputs:** markdown/PDF-approved corpus -> index files (gitignored) +
  retrieval results with sources.
- **Testing:** index rebuild deterministic; top-K metadata matches; no-result path;
  retrieval labels if available; empty corpus fails gracefully.
- **Documentation:** `docs/11_RAG_IMPLEMENTATION.md`.
- **Completion:** retrieval script runs on dev queries and returns source references.
- **Dependencies:** Phase 3.
- **Estimated person-hours:** M3 32-44; others review 2 each.

## 8. Phase 6 - Graph Algorithms and Resource Recommendation

- **Objective:** Deterministic routing and resource selection.
- **Why:** Core algorithmic contribution and the only source of route/resource truth.
- **Tasks:** graph model from CSV; heuristic (straight-line/graph-consistent); custom
  A* with heapq and explored count; Dijkstra baseline; complexity analysis; NetworkX
  verification; ambulance filter/route; hospital eligibility/rank; tests and
  benchmarks.
- **Ownership:** Member 4.
- **Prerequisites:** Phase 3 graph/resources; contracts.
- **Technologies:** Python, `heapq`, NetworkX (tests), pytest, time/`timeit`.
- **Expected files:** `src/triage/routing/graph.py`,
  `src/triage/routing/astar.py`, `src/triage/routing/dijkstra.py`,
  `src/triage/routing/heuristics.py`,
  `src/triage/resources/ambulance_service.py`,
  `src/triage/resources/hospital_service.py`,
  `tests/unit/test_astar.py`, `tests/unit/test_dijkstra.py`,
  `tests/unit/test_recommendations.py`.
- **Steps:** load graph -> implement graph validation -> Dijkstra -> A* -> compare
  on random pairs -> networkx verification -> filters -> edge cases -> benchmark.
- **Inputs/outputs:** graph + origin/destination + resources -> routes, costs, node
  counts, eligible ranked candidates and exclusion reasons.
- **Testing:** optimal cost equality with admissible heuristic; unreachable nodes;
  unavailable ambulances never selected; excluded hospitals have reasons; negative
  weight rejected.
- **Documentation:** `docs/12_ALGORITHM_DESIGN.md`.
- **Completion:** all algorithm tests pass; benchmark artifact generated.
- **Dependencies:** Phase 3.
- **Estimated person-hours:** M4 40-54; others review 2-3.

## 9. Phase 7 - AI Agent and Safety Engineering

- **Objective:** Bounded tool orchestration with deterministic safety and review.
- **Why:** Without guardrails an LLM could hallucinate resources or actions.
- **Tasks:** tool registry and schemas; orchestration pipeline; LLM composition;
  safety rules; escalation; prompt-injection handling; review state machine;
  audit event generation via storage interface; RAG vs LLM-only experiment.
- **Ownership:** Member 3; Member 1 supplies storage interface; Member 2 supplies
  extractor/ASR; Member 4 supplies tools.
- **Prerequisites:** Phases 4, 5, 6; interfaces frozen.
- **Technologies:** Pydantic, injected LLM client, Python, pytest.
- **Expected files:** `src/triage/agent/tools.py`,
  `src/triage/agent/orchestrator.py`, `src/triage/agent/prompts.py`,
  `src/triage/safety/rules.py`, `src/triage/safety/escalation.py`,
  `src/triage/safety/review.py`, `tests/unit/test_agent.py`,
  `tests/unit/test_safety.py`.
- **Steps:** define tool schemas -> fake tools -> orchestrator -> real adapters ->
  safety predicates -> property-like tests for invariants -> failure handling.
- **Inputs/outputs:** `PatientFields` + tool registry -> `RecommendationDraft` +
  safety result + audit events + required review.
- **Testing:** agent can only pick returned IDs; invalid args rejected; unsafe or
  incomplete cases force review; missing source never fabricated; injection text is
  treated as data.
- **Documentation:** `docs/13_AI_AGENT_DESIGN.md`,
  `docs/14_SAFETY_ENGINEERING.md`.
- **Completion:** offline end-to-end orchestration test with fakes passes.
- **Dependencies:** Phases 4, 5, 6.
- **Estimated person-hours:** M3 36-48; M1 4-6; M2 2-3; M4 2-3.

## 10. Phase 8 - Backend and Frontend Integration

- **Objective:** Runnable API and six-page dashboard using real contracts.
- **Why:** Converts modules into a usable operator workflow.
- **Tasks:** FastAPI app factory, routers, repositories, audit, review endpoints,
  error envelope; Streamlit six pages via API client; maps/charts; session state;
  empty/error states; approval/rejection flow.
- **Ownership:** Member 1 owns backend; Member 4 owns frontend; both integrate.
- **Prerequisites:** Phases 4-7.
- **Technologies:** FastAPI, Uvicorn, HTTPX, SQLite, Streamlit, Pandas, Plotly,
  Folium/PyDeck.
- **Expected files:** `src/triage/api/main.py`, `src/triage/api/routes/*.py`,
  `src/triage/storage/repository.py`, `src/triage/storage/audit.py`,
  `app/app.py`, `app/pages/*.py`, `app/utils/clients.py`,
  `tests/api/test_api.py`, `tests/integration/test_workflow.py`.
- **Steps:** app factory with dependency injection -> endpoints one by one with
  tests -> repositories -> review transitions -> UI client -> pages -> manual
  walkthrough -> integration test.
- **Inputs/outputs:** HTTP requests -> JSON responses; UI actions -> API calls.
- **Testing:** API with temp DB and fake adapters; malformed input; state conflicts;
  UI smoke/empty/error states; no hidden network in CI.
- **Documentation:** `docs/15_BACKEND_API_DESIGN.md`,
  `docs/16_FRONTEND_DESIGN.md`, `docs/18_INTEGRATION_GUIDE.md`.
- **Completion:** one full synthetic case runs from text/audio -> pending review ->
  approve/reject -> audit visible in UI and DB.
- **Dependencies:** Phases 4-7.
- **Estimated person-hours:** M1 26-34; M4 26-34; M2/M3 integration support 3-5 each.

## 11. Phase 9 - Testing, Evaluation and Research Analysis

- **Objective:** Measure defined metrics and comparisons on held-out data.
- **Why:** Academic contribution requires reproducible evidence, not demo numbers.
- **Tasks:** unit/integration/e2e tests; WER; extraction P/R/F1; retrieval metrics;
  tool-call accuracy; A* vs Dijkstra; latency; safety failures; five comparison
  experiments; raw artifacts and report.
- **Ownership:** Member 4 leads; each member runs metrics for their module.
- **Prerequisites:** Phase 8; frozen held-out split.
- **Technologies:** pytest, JiWER, scikit-learn, NumPy, Pandas, Plotly.
- **Expected files:** `src/triage/evaluation/runner.py`,
  `scripts/run_evaluation.py`, `tests/evaluation/*`, `experiments/<run_id>/`
  (gitignored artifacts; tracked summary in docs if appropriate),
  `docs/17_TESTING_AND_EVALUATION.md`.
- **Steps:** freeze split -> define normalization/matching -> implement metric tests
  with hand-calculated fixtures -> run experiments -> record config/env -> analyse
  errors and safety failures.
- **Inputs/outputs:** held-out data + predictions -> metric summaries and report.
- **Testing:** metric unit tests; rerun stability with seeds; coverage of failure
  paths.
- **Documentation:** evaluation report with denominators and limitations.
- **Completion:** every reported number maps to script/config/split/artifact;
  unmeasured cells explicitly empty.
- **Dependencies:** Phase 8.
- **Estimated person-hours:** M1 6-8, M2 8-10, M3 8-10, M4 14-20.

## 12. Phase 10 - Documentation, Deployment and Final Presentation

- **Objective:** Consolidate docs, clean repository, prepare demo and viva.
- **Why:** University deliverable and maintenance handover.
- **Tasks:** complete README; finalize all docs; API docs; architecture diagrams;
  evaluation report; Git cleanup; local deployment guide; slides; viva rehearsal;
  final demo script with synthetic cases only.
- **Ownership:** All; Member 1 coordinates release, Member 4 coordinates demo,
  Member 2/3 own their docs and viva sections.
- **Prerequisites:** Phase 9.
- **Technologies:** Markdown, Mermaid, Git, GitHub releases, Streamlit/Uvicorn local.
- **Expected files:** final `README.md`, `docs/*`, presentation deck, demo checklist.
- **Steps:** doc audit -> link check -> clean branches -> tag release -> rehearse
  demo -> dry-run viva questions -> record limitations.
- **Inputs/outputs:** working system + measured artifacts -> submission package.
- **Testing:** clean-machine install and demo; no secrets/artifacts tracked;
  `ruff`, `mypy`, `pytest` pass.
- **Documentation:** all 24 docs and README.
- **Completion:** another student can reproduce demo and explain every module.
- **Dependencies:** Phase 9.
- **Estimated person-hours:** M1 8-10, M2 7-10, M3 7-10, M4 8-10.

## 13. Milestones

| Milestone | End of phase | Evidence |
|---|---|---|
| M1 Contracts and docs agreed | 1 | Reviewed docs and interface agreement |
| M2 Environment reproducible | 2 | Green checks on four machines |
| M3 Data and DB ready | 3 | Regenerated fixtures, seeded DB, splits |
| M4 Independent AI modules work | 6 | Passing module tests and dev metrics |
| M5 Agent orchestration offline | 7 | End-to-end fake-adapter test |
| M6 Integrated app works | 8 | UI-driven full synthetic workflow |
| M7 Evaluation complete | 9 | Reproducible metric artifacts |
| M8 Submission ready | 10 | Final docs, demo, slides, tagged release |
