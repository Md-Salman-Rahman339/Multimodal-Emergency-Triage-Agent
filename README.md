# Multimodal Emergency Triage Agent## Member 3: Retrieval, Agent and Safety

Academic simulation only. Not for real emergencies.

- **Retrieval:** splits draft protocol documents into chunks, embeds them with `intfloat/multilingual-e5-base` and searches them with FAISS.
- **Agent:** runs a bounded set of allowlisted tools and builds summaries from fixed templates. LLM-written free text is disabled.
- **Safety and audit:** safety rules, escalation, audit logging, and helpers for human-only review.
- **Evaluation:** retrieval metrics and a RAG vs LLM-only experiment harness.
- **Documentation:** see [`docs/member3-viva-notes.md`](docs/member3-viva-notes.md).

### Known limitations

- SR-06 (conflicting information) is only partial.
- SR-17 (human-only review) and SR-19 (redacted fail-closed audit) are enforced in
  the default API application via `GuardedReviewRepository` / `GuardedAuditRepository`.
- The audit record and recommendation are saved in separate transactions.
- Retrieval scores do not reliably separate out-of-scope questions.
- The real-model RAG vs LLM experiment has not been run.
- Protocol drafts and evaluation labels still need human review.## Member 3: Retrieval, Agent and Safety

Academic simulation only. Not for real emergencies.

- **Retrieval:** splits draft protocol documents into chunks, embeds them with `intfloat/multilingual-e5-base` and searches them with FAISS.
- **Agent:** runs a bounded set of allowlisted tools and builds summaries from fixed templates. LLM-written free text is disabled.
- **Safety and audit:** safety rules, escalation, audit logging, and helpers for human-only review.
- **Evaluation:** retrieval metrics and a RAG vs LLM-only experiment harness.
- **Documentation:** see [`docs/member3-viva-notes.md`](docs/member3-viva-notes.md).

### Known limitations

- SR-06 (conflicting information) is only partial.
- SR-17 and SR-19 are not yet enforced end to end; the storage and API code needs wiring.
- The audit record and recommendation are saved in separate transactions.
- Retrieval scores do not reliably separate out-of-scope questions.
- The real-model RAG vs LLM experiment has not been run.
- Protocol drafts and evaluation labels still need human review.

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
No measured results are committed to the repository. The offline system evaluation
runner (`python scripts/run_evaluation.py --system`) computes synthetic extraction,
retrieval, A*/Dijkstra, latency and safety metrics on demand and writes gitignored
`experiments/<run>/metrics.json` artifacts consumed by the evaluation dashboard.
See [docs/project-status.md](docs/project-status.md).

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
| FastAPI backend in `src/triage/api/` | **Implemented** (routes, DI, error envelope, guarded audit/review, transcription/field/review endpoints and artifact persistence; default application wired to the real runtime via `triage.bootstrap`; text pipeline + tests passing; audio/ASR wiring deferred) |
| ASR (`speech/`), NLP extraction (`nlp/`, `llm/`) | **Implemented** (Bangla normalization, regex/hybrid extraction, optional OpenAI-compatible LLM adapter, audio preprocessing/whisper adapter; default runtime uses regex unless LLM settings are configured; audio runtime wiring deferred) |
| RAG (`rag/`), agent (`agent/`), safety (`safety/`) | **Implemented and wired** (FAISS protocol retrieval with SQLite chunk persistence, bounded orchestrator, SR-01..SR-21 deterministic safety, escalation, guarded audit/review; default runtime uses deterministic `hash` embedder unless `EMBEDDING_BACKEND=e5`) |
| Routing A*/Dijkstra (`routing/`), resources (`resources/`) | **Implemented** (validated CSV/SQLite graph, admissible haversine heuristic, deterministic Dijkstra/A*, comparator, ambulance selection and hospital eligibility/ranking with explicit exclusion reasons; fixture + service tests passing) |
| Full Streamlit dashboard in `app/` | **Implemented** (six API-backed pages, HTTPX client, shared components, review controls, measured-only evaluation view; see [docs/16_FRONTEND_DESIGN.md](docs/16_FRONTEND_DESIGN.md) and [app/README.md](app/README.md); UI + integration tests passing) |
| Evaluation harness (`scripts/run_evaluation.py`) | **Implemented** (M2 extraction/WER modes plus `--system` offline synthetic extraction, retrieval, A*/Dijkstra, latency and safety runner writing `experiments/<run>/metrics.json`) |
| Tests | **In progress** (603 passing offline: backend unit/API/integration, frontend HTTPX client/helper/Streamlit `AppTest`, real-runtime API/frontend integration, and system evaluation artifact tests; real-model ASR/LLM tests still optional/planned) |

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
endpoints can approve or reject. The module-level `app` now builds the real runtime
through `triage.bootstrap.build_default_application`, auto-seeds synthetic fixtures,
loads the SQLite graph/resources/protocol chunks and runs the real text pipeline;
`create_app` still supports injected fakes for tests. Default audit/review
repositories are wrapped by Member 3's guarded redaction and human-only review
wrappers. Audio processing is deliberately deferred (no ASR adapter in the default
runtime; audio cases record `asr_failed` and preserve unknown fields honestly).
Implemented contract notes: [docs/15_BACKEND_API_DESIGN.md](docs/15_BACKEND_API_DESIGN.md).

## 14. Frontend Architecture

Full dashboard in `app/` is **implemented** (Member 4) and calls the FastAPI
backend only through the HTTPX client in `app/utils/clients.py` (no direct DB,
CSV, or model imports). Explicit Unknown/missing and loading/empty/error states;
operator edits and approve/reject actions via API;
terminal cases read-only; evaluation page shows only measured artifacts or
"Not yet measured". Details and manual QA:
[docs/16_FRONTEND_DESIGN.md](docs/16_FRONTEND_DESIGN.md) and
[app/README.md](app/README.md). A separate self-contained Stage 1 prototype exists
in `visual-mvp/`.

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
|-- src/triage/            # Full-system package (contracts, API, storage, AI, routing/resources implemented)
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
|-- app/                   # Full Streamlit dashboard (implemented; M4)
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
| `EMBEDDING_BACKEND` | `hash` (deterministic offline embedder default) or `e5` |
| `PROTOCOL_INCLUDE_DRAFTS` | Include labelled draft protocols for local simulation (default `true`) |
| `AUTO_SEED_DATA` | Idempotently seed synthetic fixtures on startup (default `true`) |
| `DATA_DIR` | Synthetic fixtures root (default `./data`) |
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

**Full system (implemented seeds/validation/API shell, real text runtime and
Streamlit dashboard; audio/ASR wiring and optional real-model runs remain later
work):**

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

The default `triage.api.main:app` serves `/docs`, `/api/health`, resources, audit,
a real text processing pipeline (regex/hybrid extraction, FAISS retrieval,
A*/Dijkstra routing, ambulance/hospital services, deterministic safety and human
review), and an explicit not-measured evaluation summary until an artifact exists.
`python scripts/run_evaluation.py --system --run-id dev-system` writes a real
synthetic measured artifact under `experiments/` that the API and evaluation
dashboard serve. The six-page Streamlit dashboard in `app/` consumes those APIs;
frontend setup, testing and manual QA are documented in [app/README.md](app/README.md).
Audio/ASR runtime wiring remains deferred; audio cases stay pending review with
explicit `asr_failed`/unknown fields and never claim a transcript.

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

Current test suite contains backend unit/API/integration tests using fakes and
temporary SQLite, real-runtime composition/default-application tests, graph/
A*/Dijkstra/ambulance/hospital service tests, protocol-index and evaluation-runner
tests, Member 4 frontend tests in `tests/frontend/`, and real client/default-app
integration tests in `tests/integration/`. **603 tests pass offline.** Real-model
ASR/LLM tests remain optional/planned. Target tests and metrics:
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
- [Learning Resources](docs/LEARNING_RESOURCES.md) | [Glossary](docs/GLOSSARY.md) | [Project Status](docs/project-status.md) | [Remaining Tasks Guide](PROJECT_TASK_README.md) | [Stage 1 Visual MVP](visual-mvp/README.md)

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

## 31. License

No license has been selected; no license grant is implied. Confirm with the
university/supervisor before distribution.
