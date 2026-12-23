# 06 - Team Work Plan

## 1. Balance Principle

Work is divided by module ownership, not bullet-count. Each member owns a substantial
technical area, tests, documentation, integration duties, and viva topics. Estimated
effort is roughly equal at **90-110 person-hours per member** for the full-system
build (excluding Stage 1 `visual-mvp/`, which already exists). Estimates are planning
ranges; record actual hours if the supervisor requires.

| Member | Work package | Est. hours |
|---|---|---:|
| Member 1 | System architecture, backend, database, data engineering | 90-112 |
| Member 2 | Speech recognition, NLP, information extraction | 92-112 |
| Member 3 | RAG, AI agent orchestration, safety engineering | 92-112 |
| Member 4 | Algorithms, resource optimization, frontend, evaluation | 96-118 |

## 2. Role Definitions

### Member 1 - System Architecture, Backend, Database and Data Engineering

- **Modules:** `src/triage/api/`, `src/triage/storage/`, `src/triage/config/`,
  `src/triage/core/` (shared ownership), `data/` schema/fixtures validation.
- **Files:** `src/triage/api/main.py`, `src/triage/api/deps.py`,
  `src/triage/api/routes/*.py`, `src/triage/api/errors.py`,
  `src/triage/core/models.py`, `src/triage/core/enums.py`,
  `src/triage/core/exceptions.py`, `src/triage/config/settings.py`,
  `src/triage/storage/db.py`, `src/triage/storage/repository.py`,
  `src/triage/storage/audit.py`, `src/triage/storage/schema.sql`,
  `scripts/seed_db.py`, `scripts/validate_data.py`, `tests/api/*`,
  `tests/unit/test_storage.py`, `tests/unit/test_contracts.py`,
  `docs/07_DATABASE_DESIGN.md`, `docs/15_BACKEND_API_DESIGN.md`.
- **Deliverables:** architecture docs/diagrams; Pydantic contracts; FastAPI app
  factory and endpoints; SQLite schema/repositories; audit storage interface;
  synthetic data validation; API tests.
- **Dependencies:** needs `PatientFields` semantics from M2, tool result models from
  M3, route/resource models from M4 (all agreed in `core/`).
- **Testing:** API contract tests with fake adapters/temp DB; schema constraints;
  error envelope; review state transitions; no network in tests.
- **Documentation:** DB design, API documentation, OpenAPI usage, integration
  contracts.
- **Viva topics:** architecture, REST/HTTP, FastAPI DI, Pydantic validation, SQLite
  schema/transactions, audit trail, data validation, security boundaries.

### Member 2 - Speech Recognition, NLP and Patient Information Extraction

- **Modules:** `src/triage/speech/`, `src/triage/nlp/`, `src/triage/llm/` (client),
  `src/triage/evaluation/asr_metrics.py`, `extraction_metrics.py`.
- **Files:** `src/triage/speech/audio.py`,
  `src/triage/speech/whisper_adapter.py`, `src/triage/nlp/normalize.py`,
  `src/triage/nlp/regex_extractor.py`, `src/triage/nlp/extractor.py`,
  `src/triage/llm/client.py`, `src/triage/llm/prompts.py`,
  `scripts/generate_scenarios.py` (text/audio slices),
  `data/scenarios/text/*.jsonl`, `data/audio/manifest.jsonl`,
  `tests/unit/test_asr.py`, `tests/unit/test_extraction.py`,
  `tests/evaluation/test_asr_metrics.py`, `docs/09_ASR_IMPLEMENTATION.md`,
  `docs/10_NLP_EXTRACTION.md`.
- **Deliverables:** audio preprocessing; faster-whisper adapter; Bangla
  normalization; regex baseline; LLM extraction; Pydantic validation; synthetic
  text/audio data with labels; WER and extraction metrics; error analysis.
- **Dependencies:** `PatientFields` contract; config settings; synthetic audio
  generation access.
- **Testing:** golden transcript; unknown preservation; Banglish/spelling variants;
  malformed LLM output; WER on hand-calculated fixture; mock LLM in CI.
- **Documentation:** ASR guide, extraction guide, model limitations, prompt design.
- **Viva topics:** Whisper/faster-whisper architecture, why no training, WER,
  Bangla preprocessing, structured output, Pydantic, precision/recall/F1, missing
  values, LLM limitations.

### Member 3 - RAG, AI Agent, Protocol Retrieval and Safety Engineering

- **Modules:** `src/triage/rag/`, `src/triage/agent/`, `src/triage/safety/`,
  `data/protocols/`.
- **Files:** `src/triage/rag/chunker.py`, `src/triage/rag/embedder.py`,
  `src/triage/rag/faiss_store.py`, `src/triage/rag/retriever.py`,
  `scripts/build_index.py`, `data/protocols/*.md`,
  `data/protocols/provenance.json`, `src/triage/agent/tools.py`,
  `src/triage/agent/orchestrator.py`, `src/triage/agent/prompts.py`,
  `src/triage/safety/rules.py`, `src/triage/safety/escalation.py`,
  `src/triage/safety/review.py`, `tests/unit/test_rag.py`,
  `tests/unit/test_agent.py`, `tests/unit/test_safety.py`,
  `docs/11_RAG_IMPLEMENTATION.md`, `docs/13_AI_AGENT_DESIGN.md`,
  `docs/14_SAFETY_ENGINEERING.md`.
- **Deliverables:** protocol corpus with provenance; chunking; multilingual-e5
  embeddings; FAISS index; source-linked retrieval; tool schemas and orchestration;
  deterministic safety rules; review gating; audit event generation; RAG vs LLM-only
  analysis.
- **Dependencies:** Member 2 extractor/ASR interfaces; Member 4 tool interfaces;
  Member 1 storage interface.
- **Testing:** deterministic index rebuild; top-K metadata; citation correctness;
  invalid tool args; agent only picks returned IDs; safety invariant tests;
  injection tests.
- **Documentation:** RAG, agent, safety docs; tool contract tables.
- **Viva topics:** embeddings, cosine similarity, FAISS, chunking, top-K, RAG vs
  fine-tuning, prompt injection, function calling, tool validation, guardrails,
  human-in-the-loop, escalation policy.

### Member 4 - Algorithms, Resource Optimization, Frontend and Evaluation Integration

- **Modules:** `src/triage/routing/`, `src/triage/resources/`, `app/` (full
  dashboard), `src/triage/evaluation/` (runner and dashboard aggregation).
- **Files:** `src/triage/routing/graph.py`,
  `src/triage/routing/astar.py`, `src/triage/routing/dijkstra.py`,
  `src/triage/routing/heuristics.py`,
  `src/triage/resources/ambulance_service.py`,
  `src/triage/resources/hospital_service.py`, `data/graph/*.csv`,
  `app/app.py`, `app/pages/*.py`, `app/utils/*.py`,
  `src/triage/evaluation/runner.py`, `scripts/run_evaluation.py`,
  `tests/unit/test_astar.py`, `tests/unit/test_dijkstra.py`,
  `tests/unit/test_recommendations.py`, `tests/integration/test_workflow.py`,
  `docs/12_ALGORITHM_DESIGN.md`, `docs/16_FRONTEND_DESIGN.md`,
  `docs/17_TESTING_AND_EVALUATION.md`.
- **Deliverables:** synthetic graph and resource data; graph model; custom A*;
  Dijkstra; heuristic; ambulance/hospital services; six-page full dashboard;
  API integration; evaluation runner and dashboard.
- **Dependencies:** API contracts (M1), tool interface (M3), metrics functions
  (M2/M3).
- **Testing:** algorithm optimality vs NetworkX/Dijkstra; explored nodes; no-path;
  filtering invariants; UI states; end-to-end workflow.
- **Documentation:** algorithm, frontend, evaluation docs; demo script.
- **Viva topics:** graph theory, adjacency list, heapq, Dijkstra, A*, f=g+h,
  admissible heuristic, Big-O, filtering vs CSP, Streamlit, Plotly, evaluation
  design, latency, safety metrics.

## 3. Work Breakdown Structure

| Task ID | Task | Owner | Depends on | Est. hrs | Deliverable | Acceptance criteria |
|---|---|---|---|---:|---|---|
| T-01 | Requirements, scope, safety boundaries | All/M1 | - | 10-14 | docs 01-02 | Signed review |
| T-02 | Architecture, diagrams, path mapping | M1 | T-01 | 6-8 | doc 03 | Matches contracts |
| T-03 | Shared Pydantic contracts | All/M1 | T-01 | 8-10 | `core/` | Tests + 2 reviews |
| T-04 | Environment, CI, branch setup | M1 | T-01 | 4-6 | green checks | Four machines pass |
| T-05 | Scenario/text dataset | M2 | T-03 | 10-12 | `data/scenarios` | 200 validated cases, split |
| T-06 | Synthetic audio dataset + manifest | M2 | T-03 | 8-12 | `data/audio` | 30-50 clips, labels |
| T-07 | Ambulances/hospitals fixtures | M4 | T-03 | 5-7 | `data/graph` | Constraints validated |
| T-08 | Road graph + coordinates | M4 | T-03 | 7-9 | `data/graph` | Connected, weights positive |
| T-09 | Protocol corpus + provenance | M3 | T-03 | 8-10 | `data/protocols` | Approved sources, metadata |
| T-10 | SQLite schema + seed | M1 | T-03 | 10-14 | `storage/schema.sql` | FK checks, reproducible seed |
| T-11 | Data validation script | M1 | T-05..T-09 | 5-7 | `scripts/validate_data.py` | Fails on bad fixtures |
| T-12 | Audio preprocessing + ASR adapter | M2 | T-06 | 12-16 | `speech/` | Golden tests, fake model test |
| T-13 | Bangla normalization + regex baseline | M2 | T-03 | 10-14 | `nlp/` | Tests for variants |
| T-14 | LLM client + structured extraction | M2 | T-03, T-13 | 12-16 | `llm/`, `nlp/` | Schema validation, mock tests |
| T-15 | ASR/extraction metrics | M2 | T-12..T-14 | 6-8 | evaluation modules | Hand-calc fixtures pass |
| T-16 | Chunker + embedder + FAISS store | M3 | T-09 | 14-18 | `rag/` | Deterministic index, sources |
| T-17 | Retriever + retrieval metrics | M3 | T-16 | 8-10 | `rag/`, eval | Top-K tests, no-result path |
| T-18 | Graph model from CSV | M4 | T-08 | 6-8 | `routing/graph.py` | Validation tests |
| T-19 | Dijkstra | M4 | T-18 | 4-6 | `routing/dijkstra.py` | Optimality tests |
| T-20 | A* + heuristic | M4 | T-18, T-19 | 8-10 | `routing/astar.py` | Matches Dijkstra cost |
| T-21 | Ambulance service | M4 | T-07, T-20 | 6-8 | resources | Filter-first invariants |
| T-22 | Hospital service | M4 | T-07, T-20 | 8-10 | resources | Eligibility + ranking tests |
| T-23 | Tool schemas + orchestrator | M3 | T-03, T-12..T-22 | 16-20 | `agent/` | Offline e2e with fakes |
| T-24 | Safety rules + review state | M3 | T-23 | 10-14 | `safety/` | Invariant and injection tests |
| T-25 | Audit storage integration | M1+M3 | T-10, T-24 | 6-8 | `storage/audit.py` | Ordered events, queryable |
| T-26 | FastAPI endpoints | M1 | T-03, T-23 | 18-24 | `api/` | Contract tests |
| T-27 | Six-page full dashboard | M4 | T-26 | 20-26 | `app/` | Empty/error/loading states |
| T-28 | Integration workflow test | M1+M4 | T-26, T-27 | 8-10 | `tests/integration` | Full case passes |
| T-29 | Evaluation runner | M4 + all | T-15, T-17, T-28 | 12-16 | `evaluation/runner.py` | Reproducible artifacts |
| T-30 | Comparison experiments | All | T-29 | 12-16 | report/artifacts | 5 experiments defined+run |
| T-31 | Docs audit + README + slides | All | T-30 | 14-18 | final docs | Submission checklist |

## 4. Shared Interface Agreement

Before implementation, all members approve
[INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md). It freezes:

- `PatientFields`, `EmergencyCase`, `Route`, `Ambulance`, `Hospital`,
  `Recommendation`, `AuditEvent`, review enums.
- Function signatures for ASR, extraction, retrieval, tools, storage.
- API request/response JSON.
- Error codes and null semantics.

Changes require an issue, updated tests, and two reviewer approvals.

## 5. Module Dependency Graph

```mermaid
graph TD
    CORE[core/ contracts] --> SPEECH[speech/]
    CORE --> NLP[nlp/ + llm/]
    CORE --> RAG[rag/]
    CORE --> ROUTING[routing/]
    CORE --> RES[resources/]
    CORE --> STORAGE[storage/]
    CORE --> SAFETY[safety/]
    SPEECH --> AGENT[agent/]
    NLP --> AGENT
    RAG --> AGENT
    ROUTING --> RES
    RES --> AGENT
    SAFETY --> AGENT
    AGENT --> API[api/]
    STORAGE --> API
    API --> APP[app/ Streamlit]
    API --> EVAL[evaluation/]
    SPEECH --> EVAL
    NLP --> EVAL
    RAG --> EVAL
```

Rules:

- `core/`, `config/`, `routing/`, `safety/` have no framework, network, or DB imports.
- `agent/` depends on interfaces, not concrete providers.
- `api/` is the only place HTTP exists; `app/` talks only to `api/` over HTTP.
- `evaluation/` imports module interfaces, never the UI.

## 6. Git Collaboration Process

### 6.1 Branch model

- `main`: stable, releasable, protected in practice; only reviewed merges.
- `salman` (existing working branch in this repository): documentation and Stage 1
  integration branch; documentation PRs can target it before merging to `main`.
- Feature branches: `feat/<module>-<topic>`, `fix/<topic>`, `docs/<topic>`,
  `test/<topic>`.

### 6.2 Daily flow

```powershell
git switch main
git pull origin main
git switch -c feat/routing-astar
# edit, test
ruff check .
ruff format --check .
mypy
pytest
git add <files>
git commit -m "feat(routing): add A* with explored-node count"
git push -u origin feat/routing-astar
```

Open a PR with summary, test evidence, and risks. Request one reviewer (two for
`core/` and `config/`). Merge only after CI passes.

### 6.3 Merge order

1. Contracts (`core/`, `config/`) and storage schema.
2. Data fixtures and validation.
3. Independent modules (speech/nlp, rag, routing/resources) in parallel.
4. Agent/safety (needs module interfaces).
5. API endpoints.
6. Frontend integration.
7. Evaluation runner and docs.

### 6.4 Conflict resolution

Rebase the feature branch on the target branch (`git fetch origin` then
`git rebase origin/main`); resolve one file at a time; rerun checks; never force-push
shared branches. If two members must change the same shared core file, coordinate in
the PR or pair on one branch.

### 6.5 Ownership guard

- CODEOWNERS currently points to the provisional maintainer; replace with four
  GitHub handles when confirmed.
- No member edits another's owned module without a PR review from the owner.
- Shared files (`core/`, `config/`, `README.md`, CI) require two reviews.
- Do not commit `.env`, audio, databases, FAISS indexes, model weights, or
  `experiments/` raw artifacts.

## 7. Weekly Coordination

| Activity | When | Output |
|---|---|---|
| Stand-up (15 min) | Twice weekly | Blockers, next task IDs |
| Integration check | Weekly | `main` green, contract changes reviewed |
| Supervisor review | Bi-weekly or as scheduled | Feedback recorded in docs/decisions |
| Demo dry-run | From Phase 8 | Updated demo script |

## 8. Individual Presentation Split

| Member | Slides/viva section |
|---|---|
| M1 | Problem, architecture, backend/API, database, audit, security |
| M2 | ASR, Bangla NLP, extraction, WER/F1, limitations |
| M3 | RAG, embeddings/FAISS, agent tools, safety, human review |
| M4 | A*/Dijkstra, filtering, dashboard, evaluation design and metrics |

Each member must be able to answer questions about the whole system at a conceptual
level, in addition to their own module at implementation depth.
