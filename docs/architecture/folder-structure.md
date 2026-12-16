# Folder Structure

```text
emergency-triage-agent/
├── src/triage/
│   ├── __init__.py
│   ├── core/          # Pydantic models, enums, exceptions (no I/O)
│   ├── config/        # Settings loaded from env
│   ├── speech/        # faster-whisper ASR wrapper
│   ├── nlp/           # Bangla normalization, field extraction, validation
│   ├── llm/           # LLM client interface + prompts
│   ├── rag/           # chunking, embeddings, FAISS retrieval
│   ├── routing/       # graph, A*, Dijkstra, ETA
│   ├── resources/     # virtual ambulances/hospitals, constraints
│   ├── agent/         # tools + orchestrator
│   ├── safety/        # escalation policy, guardrails
│   ├── storage/       # SQLite repo + audit log
│   ├── api/           # FastAPI app, routers, schemas
│   └── evaluation/    # metrics + runners
├── app/               # Streamlit dashboard (UI only)
├── data/              # Synthetic scenarios, audio, protocols, and graph inputs
├── scripts/           # Local index, dataset, evaluation, and DB utilities
├── tests/             # Unit, integration, API, end-to-end, and evaluation tests
├── experiments/       # Measured evaluation outputs only
├── docs/              # Architecture, setup, development, safety, and roadmap docs
└── .github/           # CI, templates, ownership, and Copilot guidance
```

## Directory Responsibilities

| Directory | Responsibility and allowed contents | Must not contain | Talks to |
|---|---|---|---|
| `src/triage/` | Installable Python application package and its module boundaries | UI assets, datasets, secrets, generated model artifacts | All application modules |
| `src/triage/core/` | Pydantic domain contracts, enums, and domain exceptions; pure Python, no I/O | Framework, network, database, or model-loading code | All modules through stable contracts |
| `src/triage/config/` | Environment-backed settings and validation | Secret values or business logic | API, app, and adapters |
| `src/triage/speech/` | ASR interfaces and faster-whisper adapter | Audio datasets or UI code | NLP, config, agent |
| `src/triage/nlp/` | Bangla normalization, extraction, and field validation | Network calls or UI code | Speech, LLM, core, agent |
| `src/triage/llm/` | Injected LLM client interface and prompt templates | Credentials or direct orchestration | NLP, agent, config |
| `src/triage/rag/` | Protocol chunking, embeddings, and FAISS retrieval | Source protocol corpus or checked-in indexes | Agent, core, config |
| `src/triage/routing/` | Graph algorithms, route cost, ETA calculations | Live dispatch or external routing calls | Resources, agent, core |
| `src/triage/resources/` | Validated virtual ambulance and hospital data/contracts | Real resource inventories | Routing, agent, core |
| `src/triage/agent/` | Orchestration and tools constrained to returned resources | Unbounded model-controlled actions | NLP, RAG, routing, safety |
| `src/triage/safety/` | Escalation policies and guardrails | Automated override of human review | Agent, API, core |
| `src/triage/storage/` | SQLite repository and audit persistence interfaces | Committed database files or secrets | API, agent, core |
| `src/triage/api/` | FastAPI routes and transport schemas | Domain algorithms or UI code | Agent, storage, config |
| `src/triage/evaluation/` | Offline metrics and evaluation harness | Fabricated results or production data | Core and application interfaces |
| `app/` | Streamlit UI and presentation-only assets | Domain algorithms, secrets, real patient data | API/application interfaces |
| `data/scenarios/` | Synthetic, labeled academic scenarios | Real patient data | Scripts, evaluation |
| `data/audio/` | Local synthetic audio samples; contents ignored by Git | Real recordings or committed audio | Speech tests and evaluation |
| `data/protocols/` | Curated protocol source documents | Generated embeddings/indexes | RAG build scripts |
| `data/graph/` | Synthetic road graph and virtual resource definitions | Live location feeds | Routing and resources |
| `scripts/` | Explicit local build, generation, evaluation, and seed entry points | Reusable business logic or secrets | Package modules and data |
| `tests/` | Offline tests with mocked external services | Real patient data, network-dependent tests by default | Corresponding `src/triage/` modules |
| `experiments/` | Small, reproducible, measured evaluation outputs | Unmeasured claims, secrets, large generated artifacts | Evaluation harness and docs |
| `docs/` | Project architecture, setup, safety, and team guidance | Credentials or unverified metrics | Contributors and all modules |
| `.github/` | CI workflows, templates, ownership, Copilot instructions | Secrets or runtime application code | GitHub collaboration and CI |