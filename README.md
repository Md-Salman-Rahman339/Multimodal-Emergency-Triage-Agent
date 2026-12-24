# Multimodal Emergency Triage Agent

**A university AI Lab project - academic simulation of a Bangla
text/audio emergency intake, retrieval-augmented agent, and deterministic routing
workflow with human review.**

> **Academic simulation only.** This project is not a medical device, is not
> clinically validated, and must not be used for real emergencies, diagnosis,
> treatment, dispatch, or real patient data. All scenarios, audio, ambulances,
> hospitals, road networks and protocol documents are synthetic or approved
> educational material. Every recommendation requires a human operator's review and
> explicit approval. If uncertain, the system shows unknowns and escalates.

- **University:** United International University
- **Department:** Computer Science and Engineering
- **Project Supervisor:** [Supervisor Name]
- **Team:**
  - Member 1: [Full Name] - System Architecture, Backend, Database and Data Engineering
  - Member 2: [Full Name] - Speech Recognition, NLP and Patient Information Extraction
  - Member 3: [Full Name] - RAG, AI Agent, Protocol Retrieval and Safety Engineering
  - Member 4: [Full Name] - Algorithms, Resource Optimization, Frontend and Evaluation

## 1. Abstract

Emergency descriptions can be short, noisy, incomplete, multilingual, and
time-sensitive. A conversational model alone can hide missing fields, invent
resources, or mix free-form text with tasks requiring exact constraints. This
project studies a modular alternative: a Bangla text/audio intake pipeline, a
pretrained ASR model, Bangla/Banglish normalization and structured extraction that
preserves unknowns, source-grounded protocol retrieval with multilingual embeddings
and FAISS, a bounded tool-orchestrating agent, deterministic simulation of
ambulances/hospitals over a synthetic road graph, custom A* routing with a Dijkstra
baseline, explicit safety rules, human approval, SQLite audit logging, and a
six-page Streamlit dashboard.

The language model coordinates only allowlisted tools and may compose text from
validated tool outputs; it never determines route costs, availability, hospital
eligibility, safety outcomes, or review state. Evaluation uses separated synthetic
development and held-out data with defined metrics and comparison experiments.
Current measured results are not yet available; no numbers in this repository are
claimed as evaluation results. See [docs/project-status.md](docs/project-status.md).

## 2. Problem Statement

Bangladeshi emergency reports may be spoken or typed in Bangla or Banglish with
spelling variation, regional expressions, noise, or missing critical information
(location, consciousness, breathing, age). An operator-facing system must make
missing information visible, ground claims in sources, apply exact resource
constraints, and keep a human in control. Existing chatbot-style demos struggle to
guarantee these properties.

## 3. Motivation

- Combine speech processing, Bangla NLP, retrieval-augmented generation, graph
  search, API/UI engineering, and safety engineering in one reproducible academic
  project.
- Demonstrate measurable comparisons: A* vs Dijkstra, RAG vs LLM-only, regex vs LLM
  extraction, clean vs noisy audio, complete vs incomplete descriptions.
- Produce an explainable, auditable workflow instead of an untraceable demo.

## 4. Objectives

1. Accept Bangla text and audio; transcribe audio with a pretrained ASR model.
2. Extract location, reported symptoms, age, consciousness and breathing while
   preserving unknown values as unknown.
3. Retrieve approved protocol excerpts with source references using embeddings + FAISS.
4. Orchestrate bounded tools through an agent without granting the LLM decision
   authority over facts.
5. Filter simulated ambulances, compute A* and Dijkstra routes, filter and rank
   simulated hospitals with exclusion reasons.
6. Enforce deterministic safety rules, require human approval, persist audit events.
7. Evaluate WER, extraction P/R/F1, retrieval metrics, tool-call accuracy, routing
   comparison, latency percentiles, and safety failures on held-out synthetic data.
8. Present a six-page Streamlit dashboard that distinguishes implemented,
   simulated, and not-yet-measured information honestly.

## 5. Scope and Limitations

**In scope:** synthetic emergency text and audio, Bangla/Banglish normalization,
structured extraction, pretrained faster-whisper ASR, multilingual-e5-base + FAISS
RAG, allowlisted tool orchestration, custom A*/Dijkstra over a synthetic graph,
rule-based resource filtering/ranking, human review, SQLite audit storage, FastAPI
backend, Streamlit dashboard, pytest evaluation harness.

**Out of scope / not claimed:** clinical diagnosis or triage; replacing medical
professionals; autonomous real ambulance dispatch; connection to real emergency
services; real patient data or real calls; real-time hospital integration; live GPS
or traffic; full CSP/MILP optimization; Whisper training/fine-tuning; Docker,
Kubernetes, PostgreSQL, React, or microservices.

**Limitations:** synthetic data/audio and small corpus limit generalization; ASR
struggles with accents/Banglish/noise; LLM extraction is variable; heuristic
optimality depends on admissibility; rule-based hospital filtering is simple; no
clinical validation; no real-time data.

## 6. Current Repository Status

| Component | Status |
|---|---|
| `visual-mvp/` six-page Streamlit Stage 1 prototype | **Implemented** (self-contained; deterministic keyword extraction, simulated routing/ETA, illustrative demo evaluation values - **not measured**) |
| Deployment of `visual-mvp/` on Streamlit Community Cloud | **Deployed** (visual demo only) |
| Full-system documentation (24 docs + companions) | **Written** (describes target behaviour; distinguishes planned vs implemented) |
| Shared Pydantic contracts in `src/triage/core/` | **Implemented** (enums, models, exceptions; offline contract tests passing) |
| Application settings in `src/triage/config/` | **Implemented** (validated `.env` loading, secret-safe `SecretStr`; offline tests passing) |
| SQLite storage (`src/triage/storage/`, `scripts/seed_db.py`) | **Implemented** (`schema.sql`, `db.py`, repositories, ordered audit log, transactional/idempotent `seed_db.py`; offline tests passing) |
| Synthetic dataset validation (`scripts/validate_data.py`) | **Implemented** (graph/connectivity, resources, scenarios/gold, split leakage, provenance and PII checks; completed and tested M1-06) |
| FastAPI backend in `src/triage/api/` | **Implemented with injected fakes** (`main.py`, DI `deps.py`, error envelope, schemas, services and all documented routers; API + integration tests pass; real M2/M3/M4 orchestrator/adapters pending) |
| ASR (`speech/`), NLP extraction (`nlp/`, `llm/`) | **Planned** |
| RAG (`rag/`), agent (`agent/`), safety (`safety/`) | **Planned** |
| Routing A*/Dijkstra (`routing/`), resources (`resources/`) | **Planned** |
| Full Streamlit dashboard in `app/` | **Planned** (placeholder entry point) |
| Evaluation harness (`scripts/run_evaluation.py`) | **Planned** |
| Tests | **In progress** (`tests/unit/` contract/settings/storage/audit/repository/validation, `tests/api/` 29 API/security tests, `tests/integration/` 4 workflow tests; 178 passing offline; real-model/Streamlit/evaluation tests still planned) |

The parent scaffold's package layout is canonical: `src/triage/...`. The project
brief's alternative names (`backend/`, `ai/`, `algorithms/`, `services/`,
`frontend/`) map onto it - see
[docs/03_SYSTEM_ARCHITECTURE.md](docs/03_SYSTEM_ARCHITECTURE.md#path-mapping).

> **Security note:** the full-system placeholder `app/utils/session.py` previously
> contained unrelated code that fetched data from a public Ethereum API and executed
> downloaded JavaScript via `subprocess`. It was removed in the documentation branch.
> Do not restore or run that version from Git history.

## 7. Technology Stack

| Layer | Technologies | Why |
|---|---|---|
| Language/runtime | Python 3.11, venv | ML ecosystem, team productivity; CI uses 3.11 |
| API | FastAPI, Uvicorn, HTTPX | Typed HTTP, OpenAPI, Pydantic integration |
| Contracts | Pydantic v2, pydantic-settings | Runtime validation, structured LLM output |
| ASR | faster-whisper (pretrained Whisper) | Fast local multilingual ASR incl. Bengali; no training from scratch |
| Embeddings/RAG | Sentence Transformers, intfloat/multilingual-e5-base, FAISS CPU, cosine similarity | Multilingual semantic retrieval, local index |
| LLM | Provider-neutral `LLMClient` interface (provider TBD, configurable) | Avoid vendor lock-in; mockable tests |
| Algorithms | Custom A*, Dijkstra, `heapq`, adjacency list; NetworkX for verification | Educational transparency and comparison |
| Storage | SQLite, JSON, CSV, FAISS index files | Simple local persistence; no server DB needed |
| Frontend | Streamlit, Pandas, Plotly, Folium/PyDeck | Fast Python dashboard, charts, simulated map |
| Testing/eval | pytest, JiWER, scikit-learn, NumPy, Pandas | Standard metrics and offline tests |
| Tools | VS Code, Git, GitHub, Ruff, MyPy, pre-commit, GitHub Actions | Reproducible collaboration |

Detailed rationale and exclusions (React, PostgreSQL, Docker, Kubernetes,
microservices) are in [docs/04_TECHNOLOGY_STACK.md](docs/04_TECHNOLOGY_STACK.md).
Pretrained ASR is used because the team lacks labelled Bangla emergency audio, GPU
budget, and clinical justification for training; the contribution is integration and
evaluation, not model training.

## 8. System Architecture

Eight layers: presentation (Streamlit), API (FastAPI), AI processing (speech, NLP,
LLM), RAG/knowledge (embeddings, FAISS), algorithm/resource optimization (routing,
filters), agent orchestration, safety/human review, database/audit.

```mermaid
flowchart TB
    UI[Streamlit dashboard app/] --> API[FastAPI src/triage/api]
    API --> AGENT[Agent orchestrator src/triage/agent]
    AGENT --> ASR[ASR speech/]
    AGENT --> NLP[Extraction nlp/ + llm/]
    AGENT --> RAG[Retriever rag/ + FAISS]
    AGENT --> ROUTE[routing/ A* + Dijkstra]
    AGENT --> RES[resources/ ambulance + hospital]
    AGENT --> SAFE[safety/ rules + escalation]
    SAFE --> REV[Human review gate]
    REV --> DB[(SQLite + audit log)]
    API --> DB
    NLP --> LLM[Provider-neutral LLM client]
    RAG --> CORP[(Approved protocols)]
```

**End-to-end data flow:**
emergency input -> ASR (if audio) -> Bangla normalization -> structured extraction
-> Pydantic validation + missing fields -> RAG retrieval with sources -> agent
orchestration -> deterministic ambulance filtering -> A* routing + Dijkstra baseline
-> hospital eligibility filtering + ranking -> safety validation -> human review
(approve/reject) -> SQLite output + audit log -> evaluation/dashboard.

All diagrams (component, DFD, sequence, agent tool orchestration, ERD, team
integration) are in [docs/03_SYSTEM_ARCHITECTURE.md](docs/03_SYSTEM_ARCHITECTURE.md).

## 9. Major AI Components

1. **ASR** ([docs/09_ASR_IMPLEMENTATION.md](docs/09_ASR_IMPLEMENTATION.md)):
   audio validation/preprocessing, faster-whisper adapter, transcript metadata,
   editable transcript, WER evaluation with documented normalization.
2. **NLP extraction** ([docs/10_NLP_EXTRACTION.md](docs/10_NLP_EXTRACTION.md)):
   Bangla/Banglish normalization, regex baseline, provider-neutral LLM structured
   extraction, Pydantic validation, hybrid merge, unknown preservation, missing-field
   detection, P/R/F1 and fabricated-value metrics.
3. **RAG** ([docs/11_RAG_IMPLEMENTATION.md](docs/11_RAG_IMPLEMENTATION.md)):
   approved corpus, heading-aware chunking, multilingual-e5 embeddings with
   `query:`/`passage:` prefixes, FAISS `IndexFlatIP`, top-K retrieval, source
   metadata, Precision@K/Recall@K and attribution correctness.
4. **AI agent** ([docs/13_AI_AGENT_DESIGN.md](docs/13_AI_AGENT_DESIGN.md)):
   allowlisted tools with Pydantic schemas, Python-controlled orchestration,
   deterministic template composition by default, optional validated LLM explanation
   with citation subset checks, tool-call accuracy and failure handling.
5. **Safety** ([docs/14_SAFETY_ENGINEERING.md](docs/14_SAFETY_ENGINEERING.md)):
   explicit rules SR-01..SR-21, escalation policy, review state machine, audit
   completeness, prompt-injection defenses, fail-closed behavior.

The LLM must never independently determine route costs, ambulance availability,
hospital eligibility, or override deterministic safety checks.

## 10. Algorithms

Full definitions, pseudocode, worked examples, complexity, limitations, alternatives
and tests: [docs/12_ALGORITHM_DESIGN.md](docs/12_ALGORITHM_DESIGN.md).

- **Graph:** weighted adjacency list over synthetic road nodes/edges (`travel_time_min`).
- **Dijkstra baseline:** uniform-cost search with `heapq`, early exit, optimal for
  non-negative weights, `O((V+E) log V)`.
- **A*:** priority `f(n) = g(n) + h(n)`; heuristic is a straight-line distance /
  maximum-speed lower bound and is tested admissible (`h(n) <= true cost(n, goal)`)
  against Dijkstra distances; optimal when weights are non-negative and `h` is
  admissible (goal tested on pop). NetworkX verifies results in tests.
- **Priority queue:** `heapq` tuples `(priority, counter, node)` with stale-entry skip.
- **Ambulance filtering:** filter `status == available` first, route each candidate,
  exclude unreachable with reasons, choose lowest `(cost, id)`.
- **Hospital filtering/ranking:** rule-based predicates (open, ED active, capacity > 0,
  required facilities, reachable) then rank by route cost. This is **not** a CSP
  solver and is not described as one.
- **Retrieval:** cosine similarity on normalized embeddings, FAISS top-K, stable
  chunk-ID mapping.
- **Evaluation metrics:** WER, precision/recall/F1, Precision@K/Recall@K, route
  cost/explored nodes/runtime, p50/p95 latency, safety failures.

## 11. Dataset Design

Targets (not yet generated): ~200 synthetic Bangla/Banglish text scenarios across
road accident, cardiac, breathing difficulty, injury, unconsciousness, minor, and
incomplete categories; 30-50 synthetic audio clips (clean/noisy) with manifest and
gold transcripts; 5-10 simulated ambulances; 3-5 simulated hospitals with facility
rows; synthetic road graph (~30-60 nodes, 50-120 edges); 5-10 approved
synthetic/educational protocol documents with provenance. Splits are by template
family (dev/held-out) with frozen hashes and label review.
`scripts/validate_data.py` is implemented and validates these formats before
seeding/evaluation; see [docs/08_DATASET_DESIGN.md](docs/08_DATASET_DESIGN.md).

## 12. Database Design

SQLite schema implemented in `src/triage/storage/schema.sql` with connection and
transaction helpers in `db.py`, repositories/audit persistence in `repository.py` /
`audit.py`, and the transactional seed script `scripts/seed_db.py` (API wiring is
planned). Tables:
`emergency_cases`, `patient_information`, `ambulances`, `hospitals`,
`hospital_facilities`, `road_nodes`, `road_edges`, `routes`, `recommendations`,
`recommendation_hospitals`, `recommendation_sources`, `protocol_documents`,
`protocol_chunks`, `audit_logs`, `human_reviews`, `schema_version`. Text UUID PKs,
ISO-8601 UTC timestamps, enums enforced by CHECK, foreign keys enabled, parameterized
SQL, append-only audit events with per-case sequence, state machine
`received -> processing -> pending_review -> approved|rejected`. ERD and details:
[docs/07_DATABASE_DESIGN.md](docs/07_DATABASE_DESIGN.md). Full-system graph/resource
fixtures are still pending from the data owners; initialize the schema today with
`python scripts/seed_db.py --init-only`.

## 13. Backend Architecture

FastAPI app factory and implementation are in `src/triage/api/` with injected
dependencies (settings, orchestrator, repositories), routers for emergency
text/audio, case detail, transcript edit, field correction, ambulance/hospital
listing, recommendation recompute, review approve/reject, audit logs, evaluation
summary and health. The common error envelope carries safe messages and correlation
IDs; terminal/review state transitions are enforced server-side and only review
endpoints can approve or reject. The module-level app starts safely with a 503
placeholder orchestrator until real adapters are injected; all routes are tested
offline with `tests/fakes.py` and temporary SQLite. Implemented contract notes:
[docs/15_BACKEND_API_DESIGN.md](docs/15_BACKEND_API_DESIGN.md).

## 14. Frontend Architecture

Full dashboard in `app/` is planned and calls the API only (no direct DB/model
imports). Persistent safety banner; unknown/missing shown explicitly; loading/empty/
error states; approval/rejection via API; evaluation page shows only measured
artifacts or "not yet measured". Details:
[docs/16_FRONTEND_DESIGN.md](docs/16_FRONTEND_DESIGN.md). A separate self-contained
Stage 1 prototype exists in `visual-mvp/`.

## 15. Six Dashboard Pages (Full Target)

1. **Emergency Control Center** - case overview, ambulance availability, hospital
   overview, recent activity, case status, key metrics.
2. **Emergency Input and Audio Processing** - Bangla text, audio upload, ASR
   transcription, editable transcript, processing status.
3. **Patient Information Extraction** - location, reported symptoms, age,
   consciousness, breathing, missing fields, operator corrections.
4. **Ambulance Routing and Optimization** - available ambulances, simulated road
   network, A* route, Dijkstra baseline, ETA, route cost, explored nodes.
5. **Hospital Recommendation** - availability, ED status, capacity, simulated
   facilities, eligibility, estimated route cost, explanation, approve/reject.
6. **AI Evaluation Dashboard** - WER, extraction P/R/F1, retrieval metrics,
   tool-call accuracy, A* vs Dijkstra, route cost, p50/p95 latency, safety failures
   (only after actual evaluation runs).

## 16. Repository Structure

```text
.
|-- src/triage/            # Full-system package (core contracts implemented; other modules placeholders)
|   |-- core/              # Pydantic contracts, enums, exceptions (shared)
|   |-- config/            # Settings from environment
|   |-- api/               # FastAPI app + routes (Member 1)
|   |-- storage/           # SQLite repos + audit (Member 1)
|   |-- speech/            # Audio preprocess + ASR adapter (Member 2)
|   |-- nlp/               # Normalization + extraction (Member 2)
|   |-- llm/               # Provider-neutral LLM client (Member 2)
|   |-- rag/               # Chunking, embeddings, FAISS retriever (Member 3)
|   |-- agent/             # Tools + orchestrator (Member 3)
|   |-- safety/            # Rules, escalation, review helpers (Member 3)
|   |-- routing/           # Graph, A*, Dijkstra (Member 4)
|   |-- resources/         # Ambulance/hospital services (Member 4)
|   `-- evaluation/        # Metrics + runner (all; M4 lead)
|-- app/                   # Full Streamlit dashboard (planned; M4)
|-- visual-mvp/            # Stage 1 self-contained Streamlit prototype (implemented)
|-- data/                  # Synthetic scenarios, audio manifest, graph, protocols
|-- scripts/               # generate, validate, seed, build_index, run_evaluation
|-- tests/                 # unit, api, integration, e2e, evaluation
|-- experiments/           # Measured artifacts only (gitignored)
|-- docs/                  # 24-document guideline system + companions
`-- .github/               # CI, templates, CODEOWNERS
```

## 17. Installation (All Platforms)

Requirements: Python 3.11 recommended, Git. From repository root:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

python -m pip install -e ".[dev,ui,eval]"
cp .env.example .env   # Windows: Copy-Item .env.example .env
```

Run checks:

```bash
ruff check .
ruff format --check .
mypy
pytest
```

## 18. Windows Setup Guide

```powershell
cd "D:\Multimodal Emergency Triage Agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ui,eval]"
Copy-Item .env.example .env
ruff check .
ruff format --check .
mypy
pytest
```

Notes: use official python.org Python 3.11 (avoid MSYS2/MinGW Python for wheel
compatibility, as noted in `visual-mvp/README.md`); if PowerShell blocks activation
run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (team decision) or invoke
`.\.venv\Scripts\python.exe` directly. No Docker is required.

## 19. Environment Variables

Copy `.env.example` to `.env` and edit locally; never commit `.env`.

| Variable | Purpose |
|---|---|
| `LLM_PROVIDER` | Provider adapter name (team must choose; placeholder) |
| `LLM_API_KEY` | Provider secret (local only) |
| `LLM_MODEL` | Model identifier |
| `WHISPER_MODEL_SIZE` | faster-whisper model size (default `small`) |
| `EMBEDDING_MODEL` | `intfloat/multilingual-e5-base` |
| `DB_PATH` | SQLite path (default `./data/triage.sqlite3`) |
| `API_KEY` | Optional API auth placeholder (unused initially) |
| `ESCALATION_CONFIDENCE_THRESHOLD` | Review-escalation policy threshold (not calibrated) |
| `LOG_LEVEL` | Logging level (`DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL`) |
| `TOP_K` | RAG retrieval top-K (default `4`; validated `1-20`) |
| `MAX_UPLOAD_MB` | Audio upload size limit in MB (default `25`; `1-100`) |
| `MAX_AUDIO_SECONDS` | Audio duration limit (default `120`; `1-600`) |
| `API_BASE_URL` | Dashboard/API base URL (default `http://127.0.0.1:8000`) |
| `ALLOW_LLM_EXPLANATION` | Opt-in LLM explanation flag (default `false`) |

All settings are implemented and validated in `src/triage/config/settings.py` with
tests in `tests/unit/test_settings.py`. `LLM_API_KEY` and `API_KEY` use masked
`SecretStr` values and are never required for offline tests; keep placeholders until
the team chooses an LLM provider. Model device/compute-type settings remain future
adapter work documented in
[docs/19_DEPLOYMENT_GUIDE.md](docs/19_DEPLOYMENT_GUIDE.md).

## 20. Execution Commands

**Stage 1 visual MVP (working today):**

```powershell
cd visual-mvp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Live demo: <https://md-salman-rahman339-multimodal-emergency--visual-mvpapp-457ttz.streamlit.app/>

**Full system (implemented seeds/validation/API shell; real orchestrator adapters,
fixtures, index and UI remain later work):**

```powershell
python scripts/seed_db.py --init-only
python scripts/validate_data.py --data-dir data
python scripts/seed_db.py --data-dir data
python scripts/build_index.py --corpus data/protocols --out data/index
$env:PYTHONPATH = "src"
uvicorn triage.api.main:app --reload --port 8000
$env:API_BASE_URL = "http://127.0.0.1:8000"
streamlit run app/app.py
python scripts/run_evaluation.py --split test --out experiments/run-001
```

The default `triage.api.main:app` serves `/docs`, `/api/health`, resources, audit and
an explicit not-measured evaluation summary, and returns safe `503` for
pipeline/recompute routes until Member 3's orchestrator is injected through
`create_app`. `validate_data.py` currently reports missing fixtures because
`data/` holds placeholders; real fixtures/adapters/index/UI/evaluation commands
remain pending Member 2/3/4 work.

## 21. API Documentation

Implemented endpoints are documented in
[docs/15_BACKEND_API_DESIGN.md](docs/15_BACKEND_API_DESIGN.md) and generated as
OpenAPI by FastAPI: `POST /api/emergency/text`, `POST /api/emergency/audio`,
`GET /api/emergency/{case_id}`, `POST /api/emergency/{case_id}/transcript`,
`PUT /api/emergency/{case_id}/fields`, `GET /api/ambulances`, `GET /api/hospitals`,
`POST /api/recommendations`, `POST /api/reviews/{case_id}/approve`,
`POST /api/reviews/{case_id}/reject`, `GET /api/audit-logs`,
`GET /api/evaluation/summary`, `GET /api/health`. Run the API locally and open
`http://127.0.0.1:8000/docs` for OpenAPI docs. Request authentication (`API_KEY`) is
not enforced yet; this is local academic-simulation scope only.

## 22. Testing Commands

```bash
pytest                          # offline suite (CI runs this)
pytest -m "not slow"
pytest tests/unit/test_astar.py
ruff check .
ruff format --check .
mypy
python scripts/check_sensitive_files.py
```

Current test suite contains unit tests in `tests/unit/` (contracts, settings,
storage/seed, audit, repositories, dataset validation), 29 API/security tests in
`tests/api/` and 4 end-to-end backend workflow tests in `tests/integration/` using
fakes and temporary SQLite (178 tests passing offline). Real-model, Streamlit/E2E
and measured evaluation tests remain planned. Target tests and metrics:
[docs/17_TESTING_AND_EVALUATION.md](docs/17_TESTING_AND_EVALUATION.md).

## 23. Evaluation Methodology

Held-out synthetic split, frozen before experiments. Metrics: WER
`(S+D+I)/N`; extraction precision/recall/F1 + fabricated-value rate; retrieval
Precision@K/Recall@K/attribution correctness; A* vs Dijkstra cost/explored nodes/
runtime; tool-call accuracy/invalid rate; safety rule violations; audit
completeness; p50/p95 latency. Five experiments: RAG vs LLM-only; A* vs Dijkstra;
regex vs LLM vs hybrid extraction; clean vs noisy audio; complete vs incomplete
descriptions. Report every number with n, config, model, hardware, and artifact.
**No results are invented; unrun cells stay "not yet measured".**

## 24. Team Allocation and Workload

Approximate planning effort for the full-system build: 340-460 person-hours total.

| Member | Work package | Est. hours | Primary files/modules |
|---|---|---:|---|
| Member 1 | Architecture, FastAPI backend, SQLite, data engineering, contracts | 90-112 | `core/`, `config/`, `api/`, `storage/`, `scripts/seed_db.py`, `scripts/validate_data.py` |
| Member 2 | Bangla ASR, normalization, extraction, synthetic text/audio, ASR/NLP metrics | 92-112 | `speech/`, `nlp/`, `llm/`, `evaluation/asr_metrics.py`, `evaluation/extraction_metrics.py`, `data/scenarios/`, `data/audio/` |
| Member 3 | RAG/FAISS, agent orchestration, safety, protocol corpus, retrieval/agent metrics | 92-112 | `rag/`, `agent/`, `safety/`, `data/protocols/`, `scripts/build_index.py`, `evaluation/retrieval_metrics.py`, `evaluation/agent_metrics.py` |
| Member 4 | A*/Dijkstra, resource filters, six-page dashboard, evaluation runner, graph data | 96-118 | `routing/`, `resources/`, `app/`, `data/graph/`, `evaluation/runner.py`, `scripts/run_evaluation.py` |

Work packages are balanced by implementation complexity, learning, testing, docs and
integration. Full task IDs, dependencies, acceptance criteria and member guides:
[docs/06_TEAM_WORK_PLAN.md](docs/06_TEAM_WORK_PLAN.md) and
[docs/21_TEAM_MEMBER_1_GUIDE.md](docs/21_TEAM_MEMBER_1_GUIDE.md) through
[docs/24_TEAM_MEMBER_4_GUIDE.md](docs/24_TEAM_MEMBER_4_GUIDE.md).

### Member 1 - System Architecture, Backend, Database and Data Engineering

- **Responsibilities:** architecture/folder structure/diagrams; SQLite schema;
  Pydantic contracts; FastAPI app + endpoints; repositories/CRUD; audit storage;
  synthetic data validation/seeding; backend tests; API/DB docs.
- **Deliverable:** functional backend foundation with DB, API contracts, synthetic
  data access, audit storage.
- **Testing:** contracts, settings, storage/audit, endpoint success/error/state tests
  with temp DB and fakes.
- **Docs:** `07_DATABASE_DESIGN.md`, `15_BACKEND_API_DESIGN.md`,
  `03_SYSTEM_ARCHITECTURE.md`.
- **Presentation/viva:** architecture, REST/FastAPI, Pydantic, SQLite/ERD, audit,
  review state machine, security.

### Member 2 - Speech Recognition, NLP and Patient Information Extraction

- **Responsibilities:** Bangla ASR research/integration; audio preprocessing;
  transcription + WER; Bangla normalization; regex and LLM structure extraction;
  unknown preservation; synthetic text/audio; extraction metrics.
- **Deliverable:** Bangla text/audio pipeline producing validated structured fields.
- **Testing:** audio validation, fake ASR, normalization, extraction variants,
  malformed LLM output, hand-calculated WER/P/R/F1.
- **Docs:** `09_ASR_IMPLEMENTATION.md`, `10_NLP_EXTRACTION.md`.
- **Presentation/viva:** Whisper/faster-whisper, pretrained rationale, WER,
  Bangla NLP, structured output, precision/recall/F1, model limitations.

### Member 3 - RAG, AI Agent, Protocol Retrieval and Safety Engineering

- **Responsibilities:** protocol corpus + provenance; chunking; e5 embeddings; FAISS;
  top-K retrieval with sources; tool schemas; orchestration; deterministic safety;
  escalation; review requirements; audit event generation; RAG vs LLM-only design.
- **Deliverable:** RAG + agent pipeline with deterministic safety boundaries and
  human approval.
- **Testing:** chunk determinism, FAISS round-trip, retrieval metadata/no-result,
  tool validation/failure, safety rules, injection.
- **Docs:** `11_RAG_IMPLEMENTATION.md`, `13_AI_AGENT_DESIGN.md`,
  `14_SAFETY_ENGINEERING.md`.
- **Presentation/viva:** embeddings/cosine/FAISS, RAG, tool calling, guardrails,
  prompt injection, human-in-the-loop, retrieval evaluation.

### Member 4 - Algorithms, Resource Optimization, Frontend and Evaluation Integration

- **Responsibilities:** synthetic graph/resources; graph model; custom A*; Dijkstra
  baseline; comparison/complexity; ambulance/hospital filtering/ranking; tool
  integration; six-page dashboard; API integration; maps/charts; evaluation dashboard
  and runner; end-to-end tests.
- **Deliverable:** routing/recommendation algorithms, integrated dashboard,
  visualization, evaluation.
- **Testing:** optimality vs NetworkX, heuristic admissibility, resource invariants,
  metric fixtures, UI states, e2e workflow.
- **Docs:** `12_ALGORITHM_DESIGN.md`, `16_FRONTEND_DESIGN.md`,
  `17_TESTING_AND_EVALUATION.md`.
- **Presentation/viva:** graph/heap/A*/Dijkstra, `f=g+h`, admissibility, Big-O,
  filtering (not CSP), Streamlit, evaluation/latency.

## 25. Team Integration Workflow

1. Ratify [docs/INTERFACE_AGREEMENT.md](docs/INTERFACE_AGREEMENT.md) before coding.
2. Implement contracts (`core/`, `config/`), then storage.
3. Build independent modules in parallel behind interfaces with fakes in `tests/`.
4. Wire agent/orchestrator to tools; expose API; connect dashboard; run integration
   tests with fakes and temp DB.
5. Run evaluation on held-out split; report only measured values.
6. Git: feature branches, Conventional Commits, PR review (two reviews for
   `core/`, `config/`, CI), CI must pass, merge in dependency order. Exact commands
   and conflict resolution: [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md). No member
   edits another's module without owner review; no direct pushes to `main`/`salman`.

## 26. Development Phases

Ten phases with objectives, tasks, owners, files, inputs/outputs, testing,
completion criteria, dependencies and hours:
[docs/05_DEVELOPMENT_ROADMAP.md](docs/05_DEVELOPMENT_ROADMAP.md).

1. Requirement Analysis and System Design
2. Environment and Project Setup
3. Dataset and Database Development
4. ASR and NLP Development
5. RAG and Knowledge Retrieval
6. Graph Algorithms and Resource Recommendation
7. AI Agent and Safety Engineering
8. Backend and Frontend Integration
9. Testing, Evaluation and Research Analysis
10. Documentation, Deployment and Final Presentation

## 27. Future Development

- BM25 hybrid retrieval and cross-encoder reranking (only if measured need).
- Larger synthetic corpus and real-world-robustness study with supervisor approval.
- Expand graph/resource scenarios and multi-casualty optimization (explicitly out of
  current scope; would require documented design).
- Optional hosted demo with security review (no real data, clear disclaimer).
- Provider/model comparison for extraction and composition under fixed prompts.
- Bootstrap confidence intervals for small-sample metrics.

## 28. Documentation Map

Start at [docs/README.md](docs/README.md). Highlights:

- [01 Project Overview](docs/01_PROJECT_OVERVIEW.md) | [02 Requirements](docs/02_REQUIREMENTS.md) | [03 Architecture](docs/03_SYSTEM_ARCHITECTURE.md) | [04 Technology Stack](docs/04_TECHNOLOGY_STACK.md)
- [05 Roadmap](docs/05_DEVELOPMENT_ROADMAP.md) | [06 Team Work Plan](docs/06_TEAM_WORK_PLAN.md) | [Interface Agreement](docs/INTERFACE_AGREEMENT.md) | [Git Workflow](docs/GIT_WORKFLOW.md)
- [07 Database](docs/07_DATABASE_DESIGN.md) | [08 Dataset](docs/08_DATASET_DESIGN.md) | [15 Backend API](docs/15_BACKEND_API_DESIGN.md) | [16 Frontend](docs/16_FRONTEND_DESIGN.md)
- [09 ASR](docs/09_ASR_IMPLEMENTATION.md) | [10 NLP](docs/10_NLP_EXTRACTION.md) | [11 RAG](docs/11_RAG_IMPLEMENTATION.md) | [12 Algorithms](docs/12_ALGORITHM_DESIGN.md) | [13 Agent](docs/13_AI_AGENT_DESIGN.md) | [14 Safety](docs/14_SAFETY_ENGINEERING.md)
- [17 Testing/Evaluation](docs/17_TESTING_AND_EVALUATION.md) | [18 Integration](docs/18_INTEGRATION_GUIDE.md) | [19 Deployment](docs/19_DEPLOYMENT_GUIDE.md) | [20 Viva](docs/20_VIVA_PREPARATION.md)
- Member guides: [M1](docs/21_TEAM_MEMBER_1_GUIDE.md) | [M2](docs/22_TEAM_MEMBER_2_GUIDE.md) | [M3](docs/23_TEAM_MEMBER_3_GUIDE.md) | [M4](docs/24_TEAM_MEMBER_4_GUIDE.md)
- [Learning Resources](docs/LEARNING_RESOURCES.md) | [Glossary](docs/GLOSSARY.md) | [Project Status](docs/project-status.md) | [Stage 1 Visual MVP](visual-mvp/README.md)

## 29. Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/GIT_WORKFLOW.md](docs/GIT_WORKFLOW.md).
All contributions must preserve the academic-simulation boundary: synthetic data
only, no secrets, no fabricated metrics, tests for behavior changes, docs updated in
the same PR.

## 30. References and Learning Resources

Official docs and per-member study order: [docs/LEARNING_RESOURCES.md](docs/LEARNING_RESOURCES.md).
Key links: [Python](https://docs.python.org/3/tutorial/),
[Git](https://git-scm.com/doc),
[FastAPI](https://fastapi.tiangolo.com/tutorial/),
[Pydantic](https://docs.pydantic.dev/latest/),
[Streamlit](https://docs.streamlit.io/),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[Whisper](https://github.com/openai/whisper),
[Sentence Transformers](https://sbert.net/),
[multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base),
[FAISS](https://faiss.ai/),
[NetworkX](https://networkx.org/documentation/stable/),
[SQLite](https://www.sqlite.org/docs.html),
[Pandas](https://pandas.pydata.org/docs/),
[NumPy](https://numpy.org/doc/),
[Plotly](https://plotly.com/python/),
[pytest](https://docs.pytest.org/en/stable/),
[JiWER](https://github.com/jitsi/jiwer),
[OpenAI API](https://platform.openai.com/docs/),
[A* introduction](https://www.redblobgames.com/pathfinding/a-star/introduction.html).

## 31. Team Member 1 — Completion Summary, Routes and Usage

**Member 1:** Md. Salman Rohoman Nayeem — System Architecture, Backend, Database and
Data Engineering.

**Status:** all 13 Member 1 subtasks are complete for the Member 1 owned scope and
merged into `main` (see Git history for the latest merge commit). Real integration
with Members 2, 3 and 4 remains blocked/documented because their modules, fixtures
and dashboard are still placeholders. No full-system metrics are claimed.

### 31.1 Subtask Summary

| ID | Built / files / routes | How to use | How to test |
|---|---|---|---|
| M1-01 Requirements, architecture and docs | Updated `docs/03_SYSTEM_ARCHITECTURE.md` (ownership/path mapping, component diagrams, DFD, sequence, tool boundary, ERD, failure boundaries, decisions, OD-01–OD-09); added `docs/TEAM_MEMBER_1_INITIAL_ASSESSMENT.md`, `docs/TEAM_MEMBER_1_PHASE_MAPPING.md` | Read architecture doc; section 12 tracks open decisions | Review diagrams/docs against contracts/DB/API; no code test |
| M1-02 Shared Pydantic contracts | `src/triage/core/enums.py`, `models.py`, `exceptions.py`, `protocols.py`, `__init__.py`: strict `extra="forbid"`, UTC timestamps, derived missing fields, review/approval invariants | `from triage.core.models import CaseRecord, PatientFields, ...` | `pytest -q tests/unit/test_contracts.py` (61 tests) |
| M1-03 Configuration/settings | `src/triage/config/settings.py`, `.env.example`: pydantic-settings, env override, bounds for `TOP_K`, `MAX_UPLOAD_MB`, `MAX_AUDIO_SECONDS`, threshold, URL, log level, `SecretStr` secrets, safe masking | `Copy-Item .env.example .env`; edit local `.env`; never commit; real LLM key optional for offline work | `pytest -q tests/unit/test_settings.py` (40 tests) |
| M1-04 SQLite schema/helpers/seeding | `src/triage/storage/schema.sql` (16 tables, FKs, CHECK/UNIQUE constraints, indexes, `schema_version`), `db.py` (`connect`, `init_db`, `transaction`, UTC helpers), `scripts/seed_db.py` (idempotent upserts, `--init-only`, `--reset`, single-transaction rollback) | Run `seed_db.py --init-only`; validate then seed with `--data-dir data`; full seed needs M2/M3/M4 fixtures | `pytest -q tests/unit/test_storage.py` (11 tests) |
| M1-05 Repositories and audit | `src/triage/storage/repository.py`, `audit.py`: case/patient, ambulance, hospital/facility, route, recommendation/rankings/sources, protocol metadata/chunk and review repositories; atomic approve/reject transaction; per-case ordered append-only audit under `BEGIN IMMEDIATE` | Inject into `create_app` or use `SQLiteCaseRepository(db_path)` etc. | `pytest -q tests/unit/test_repository.py tests/unit/test_audit.py` (14 + 9 tests) |
| M1-06 Synthetic dataset validation | `scripts/validate_data.py`: scenario JSONL/gold/missing fields, split-family leakage, duplicate text, graph/connectivity/weights, resource CSVs, protocol provenance/checksums, PII-like pattern checks without echoing values | `$env:PYTHONPATH="src"; python scripts/validate_data.py --data-dir data` | `pytest -q tests/unit/test_validate_data.py` (9 tests); real `data/` currently reports missing fixtures as expected |
| M1-07 App factory/errors | `src/triage/api/main.py`, `deps.py`, `errors.py`: `create_app` DI, lifespan schema init, correlation-ID middleware, standard error envelope, safe exception handlers, `/api/health`, safe 503 `_UnavailableOrchestrator` placeholder | Start API with Uvicorn; open `/docs`; inject real orchestrator via `create_app` for pipeline routes | `pytest -q tests/api/test_meta_api.py tests/api/test_api_security.py` (4 + 4 tests) |
| M1-08 Emergency/input endpoints | `src/triage/api/schemas.py`, `services.py`, `routes/emergency.py`: `POST /api/emergency/text`, `POST /api/emergency/audio`, `GET /api/emergency/{case_id}`, `POST /api/emergency/{case_id}/transcript`, `PUT /api/emergency/{case_id}/fields`; text/audio validation, generated temp filenames + cleanup, failure audit | Call via `/docs` or JSON/multipart; workflow tested with `TestClient` and `FakeOrchestrator` | `pytest -q tests/api/test_emergency_api.py` (11 tests) |
| M1-09 Resource/recommendation endpoints | `src/triage/api/routes/resources.py`: `GET /api/ambulances` (optional validated status filter), `GET /api/hospitals` (facilities), `POST /api/recommendations` (delegates to `Orchestrator.recompute`); `synthetic: true`; API does not bypass eligibility/routing rules | Seed resources or use test fixtures; call via `/docs` | `pytest -q tests/api/test_resources_api.py` (3 tests) |
| M1-10 Review/audit/evaluation endpoints | `routes/reviews.py`, `routes/audit.py`, `routes/evaluation.py`: `POST /api/reviews/{case_id}/approve`, `POST /api/reviews/{case_id}/reject`, `GET /api/audit-logs`, `GET /api/evaluation/summary`; transactional review/audit, bounded filters, explicit `not_measured` empty state, file artifact provider strips path-like keys | Approve/reject with `{"reviewer":"operator","notes":"..."}`; query `GET /api/audit-logs?case_id=...`; evaluation returns empty state until measured `experiments/<run>/metrics.json` exists | `pytest -q tests/api/test_review_api.py tests/api/test_audit_api.py tests/api/test_meta_api.py` (4 + 3 + 4 tests) |
| M1-11 Backend/storage/API testing | Offline suite in `tests/unit/` (145 tests), `tests/api/` (29 tests), `tests/integration/` (4 tests): contracts, settings, schema/seed, repositories/audit, validation, routes, error envelope, correlation IDs, path traversal, audio limits, review concurrency, prompt injection | Run all checks from repo root | `pytest -q` — **178 passed**; Ruff/format/MyPy/sensitive-file checks pass; one upstream TestClient deprecation warning only |
| M1-12 Integration/code review | `tests/fakes.py` deterministic `FakeOrchestrator`, `tests/conftest.py`, `tests/integration/test_workflow.py`: text edit+approve, audio transcript edit+reject, prompt-injection non-approval, recompute tool-failure fail-closed, audit ordering; `docs/18_INTEGRATION_GUIDE.md` actual wiring | Use `create_app(...)` injection points; tests run offline with temp SQLite | `pytest -q tests/integration/test_workflow.py` (4 tests); real M2/M3/M4 adapters still blocked (placeholders) |
| M1-13 Docs/viva/release | Updated `README.md`, `docs/03`, `07`, `08`, `15`, `17`, `18`, `19`, `20`, `INTERFACE_AGREEMENT`, `project-status`, `docs/README`; added `docs/TEAM_MEMBER_1_VIVA_AND_RELEASE.md`, `docs/TEAM_MEMBER_1_RELEASE_CHECKLIST.md`, phase mapping/assessment updates | Read viva notes and release checklist before demo/exam | Final verification + merge/push completed; working tree clean |

### 31.2 API Route Map

- `POST /api/emergency/text` — create text case and run pipeline
- `POST /api/emergency/audio` — validate/upload audio and run pipeline
- `GET /api/emergency/{case_id}` — full case detail (case, recommendation, sources, hospital entries, routes, review, audit, flags)
- `POST /api/emergency/{case_id}/transcript` — operator transcript correction + recompute
- `PUT /api/emergency/{case_id}/fields` — partial operator field correction + recompute
- `GET /api/ambulances` — simulated ambulances, optional `status` filter
- `GET /api/hospitals` — simulated hospitals with facilities
- `POST /api/recommendations` — recompute recommendation for existing pending-review case
- `POST /api/reviews/{case_id}/approve` / `reject` — human review decision
- `GET /api/audit-logs` — ordered audit query (`case_id`, `event_type`, `limit` 1–500)
- `GET /api/evaluation/summary` — measured artifacts or explicit `not_measured` empty state
- `GET /api/health` — safe DB/index health status

Errors use `{"error":{"code","message","details","correlation_id"}}` and return
`X-Correlation-ID`. Review/audit/state transitions are enforced server-side; only
review endpoints can set `approved`/`rejected`.

### 31.3 How to Use the Complete Project

```powershell
# Environment (current local .venv is Python 3.12.7 with minimal backend/test deps;
# a fresh clone can install the full declared dependencies with the command below)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev,ui,eval]"
Copy-Item .env.example .env   # edit locally; never commit

# Full offline verification
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe scripts\check_sensitive_files.py

# Data preparation (schema init works now; fixtures are pending from M2/M3/M4)
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\seed_db.py --init-only
.\.venv\Scripts\python.exe scripts\validate_data.py --data-dir data
.\.venv\Scripts\python.exe scripts\seed_db.py --data-dir data

# Run API and read OpenAPI docs
.\.venv\Scripts\python.exe -m uvicorn triage.api.main:app --reload --port 8000
# open http://127.0.0.1:8000/docs
```

Default module-level app serves `/docs`, `/api/health`, resource listings, audit
queries and `not_measured` evaluation summary; pipeline/recommendation routes return
safe `503 service_unavailable` until Member 3's real orchestrator is injected through
`create_app`. Full backend workflow is exercised offline by `tests/api/` and
`tests/integration/` using `FakeOrchestrator` and temporary SQLite.

### 31.4 Verification and Merge Record

- Offline suite: **178 tests passed**
- `ruff check .`, `ruff format --check .`, strict `mypy`, sensitive-file check passed
- No `.env`, `.sqlite`, `.faiss`, audio or model artifacts tracked
- Member 1 new commits since baseline: **30+** (all meaningful implementation,
  tests and documentation; merge history includes `salman` → `main`)
- Both `main` and `salman` are pushed to origin; no force-push/history rewrite
- Merge diff at integration: **58 files changed, 13,617 insertions(+), 261 deletions(-)**

### 31.5 Remaining External Blockers and Open Decisions

1. Real M2 ASR/NLP/LLM, M3 RAG/agent/safety and M4 routing/resources/dashboard are
   still placeholders; inject them through `create_app` when delivered.
2. Real synthetic fixtures are absent; running `validate_data.py`/full `seed_db.py`
   reports missing files as intended until M2/M3/M4 deliver `data/`.
3. Team ratification of `docs/INTERFACE_AGREEMENT.md` and confirmation of open
   decisions `OD-01`, `OD-02`, `OD-04`, `OD-07` remain required (`OD-03/05/07/09`
   have provisional M1-04 resolutions).
4. `API_KEY` request authentication is not enforced; local academic-simulation scope
   only — do not expose publicly without an authentication design.
5. No measured evaluation metrics exist; `/api/evaluation/summary` correctly reports
   `not_measured` and Stage 1 `visual-mvp/` evaluation values are illustrative.
6. Detailed release/viva material: `docs/TEAM_MEMBER_1_VIVA_AND_RELEASE.md` and
   `docs/TEAM_MEMBER_1_RELEASE_CHECKLIST.md`.

## 32. License

No license has been selected; no license grant is implied. Confirm with the
university/supervisor before distribution.
