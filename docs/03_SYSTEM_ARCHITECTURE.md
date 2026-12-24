# 03 - System Architecture

**Status:** Target architecture for the full system, reviewed in M1-01 against the
current repository baseline. This document describes intended structure and
contracts; implementation status is recorded in section 1.1 and in
[project-status.md](project-status.md).

**Owner:** Member 1 (co-maintained with all module owners). Cross-module contracts
remain subject to ratification in [INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md).

## 1. Architectural Goals

- Separate probabilistic components (ASR, LLM extraction, LLM composition) from
  deterministic components (validation, filtering, graph search, safety, audit).
- Keep domain and algorithm code independent of FastAPI, Streamlit, databases and
  external model services so it is unit-testable offline.
- Make every recommendation explainable and traceable to input, tool result, or
  source citation.
- Require human approval for important outputs.
- Stay local-first and simple: one Python process for the API, one for the UI, SQLite
  and local FAISS files. No microservices.

### 1.1 Current Implementation Baseline (2026-12-24)

The diagrams in this document are the target full-system design. They are not
evidence that the full system is implemented.

| Component area | Current evidence | Status |
|---|---|---|
| Stage 1 prototype (`visual-mvp/`) | Self-contained Streamlit app, CSV fixtures and illustrative evaluation values | Implemented prototype; separate from the full system; evaluation values are not measured results |
| Shared contracts (`src/triage/core/`) | `enums.py`, `models.py`, `exceptions.py`, `__init__.py`; `tests/unit/test_contracts.py` | Implemented and unit-tested (M1-02); team review pending |
| Configuration (`src/triage/config/`) | `settings.py`, `__init__.py`; `tests/unit/test_settings.py` | Implemented and unit-tested (M1-03) |
| Storage and audit (`src/triage/storage/`) | `schema.sql`, `db.py`, `repository.py`, `audit.py` implemented and tested; seed script implemented | Implemented and unit-tested (M1-04/M1-05); API integration pending |
| FastAPI backend (`src/triage/api/`) | `main.py`, `deps.py`, `errors.py`, `schemas.py`, `services.py`, `routes/*`; API/security/integration tests implemented | Implemented with injected fake orchestrator and temp DB (M1-07..M1-12); real M2/M3/M4 adapters pending; default app returns safe 503 for pipeline routes |
| ASR/NLP/LLM (`speech/`, `nlp/`, `llm/`) | Package placeholders only | Not implemented |
| RAG/agent/safety (`rag/`, `agent/`, `safety/`) | Package placeholders only | Not implemented |
| Routing/resources (`routing/`, `resources/`) | Package placeholders only | Not implemented |
| Full dashboard (`app/`) | Safe placeholder entry point | Not implemented |
| Synthetic full-system datasets (`data/scenarios/`, `graph/`, `protocols/`, `audio/`) | README placeholders only | Not implemented |
| Scripts (`seed_db.py`, `generate_scenarios.py`, `build_index.py`, `run_evaluation.py`) | `seed_db.py` and `validate_data.py` implemented and tested; other scripts TODO | Partially implemented (schema/seed/validation) |
| Tests (`tests/`) | Unit tests (contracts/settings/storage/audit/repository/data validation), API/security tests (`tests/api/`) and integration workflow tests (`tests/integration/`) with fakes/temp SQLite | 178 tests passing offline; real-model/UI/evaluation tests still pending |

The repository uses the canonical `src/triage/` layout. The Stage 1
`visual-mvp/` prototype remains intentionally self-contained and is not modified by
the full-system backend work.

### 1.2 Architecture Decisions Recorded in M1-01

1. **API layer stays thin.** FastAPI routers validate transport input, call injected
   `Orchestrator`/resource/repository protocols, and map domain errors to the error
   envelope. Routes do not call ASR, embeddings, LLM providers, routing algorithms or
   SQL directly.
2. **Dependency injection at the app factory.** `create_app(...)` receives settings,
   orchestrator, resource services, repositories and any required evaluation
   configuration; tests inject fakes and a temporary SQLite database. No module-level
   network or database singletons are used.
3. **Shared contracts and protocols are separate from frameworks.** Pydantic models,
   enums and domain exceptions live in `src/triage/core/`. Service protocols live in
   `src/triage/core/protocols.py` and storage protocols in
   `src/triage/storage/contracts.py` (placement per the ownership table in
   `INTERFACE_AGREEMENT.md`, pending team ratification). Domain and algorithm code
   imports no FastAPI, Streamlit, network or database modules.
4. **Transport models are separate.** HTTP request/response models live in
   `src/triage/api/schemas.py` and import domain models from `core/`; this resolves
   the `api/schemas.py` vs `api/schemas/` documentation difference in favour of the
   single module listed in the Member 1 guide.
5. **Only the review workflow can approve or reject.** The state machine is enforced
   in the backend service/storage transaction used exclusively by review endpoints.
   Neither the agent nor any LLM can change case status to `approved` or `rejected`.
6. **Persistence is deterministic and append-only.** Repositories use parameterized
   SQL only; audit events are inserted through `AuditRepository.append` with a
   per-case sequence number assigned atomically inside a transaction. No application
   endpoint updates or deletes audit rows.
7. **Fail closed and retain unknowns.** Missing fields stay `None`/`unknown`/`[]`;
   tool, extraction, retrieval or LLM failures produce flags/error events and remain
   in `pending_review` or `failed`, never `approved`.
8. **The target flow for audio uploads follows the orchestrator contract.** The API
   validates the multipart request and delegates pipeline execution to the injected
   orchestrator; the agent design assigns the `transcribe_audio` tool to M2's ASR
   adapter. A conflicting note in `09_ASR_IMPLEMENTATION.md` section 6 (API calling
   ASR directly) is recorded as an open cross-member decision below.

## 2. Path Mapping

The project brief names directories `backend/`, `ai/`, `algorithms/`, `services/`,
`frontend/`. This repository already uses a single installable package under
`src/triage/` plus `app/`. The canonical target layout is:

| Brief path | Repository path (canonical) | Owner | Purpose |
|---|---|---|---|
| `backend/main.py`, `backend/api/` | `src/triage/api/` | M1 | FastAPI app factory, dependencies, errors, transport schemas and routers |
| `backend/config.py` | `src/triage/config/` | M1 | Validated environment settings |
| `backend/schemas/`, `backend/models/` | `src/triage/core/` (domain) + `src/triage/api/schemas.py` (HTTP transport) | M1 (shared review) | Pydantic domain contracts, enums, exceptions, service protocols; transport request/response models |
| `backend/database/` | `src/triage/storage/` | M1 | SQLite schema, connection/transaction helpers, repositories and append-only audit log |
| `ai/asr/` | `src/triage/speech/` | M2 | faster-whisper adapter, audio preprocessing |
| `ai/nlp/`, `ai/extraction/` | `src/triage/nlp/`, `src/triage/llm/` | M2 | Normalization, regex baseline, structured extraction and provider-neutral LLM client |
| `ai/rag/` | `src/triage/rag/` | M3 | Chunking, embeddings, FAISS retrieval |
| `ai/agent/`, `ai/tools/`, `ai/safety/` | `src/triage/agent/`, `src/triage/safety/` | M3 | Orchestration, allowlisted tools, safety rules and escalation helpers |
| `algorithms/astar.py`, `dijkstra.py`, `graph.py` | `src/triage/routing/` | M4 | Graph model, admissible heuristic, A*, Dijkstra |
| `services/ambulance_service.py`, `hospital_service.py` | `src/triage/resources/` | M4 | Deterministic filtering, ranking and exclusion reasons |
| `ai/evaluation/` | `src/triage/evaluation/` | M4 lead + all | Metric functions, evaluation runner and report aggregation |
| `frontend/app.py`, `frontend/pages/` | `app/` (full) and `visual-mvp/` (Stage 1) | M4 | Streamlit operator dashboard; Stage 1 prototype stays standalone |
| `data/` | `data/` | M2/M3/M4 data slices; M1 validation/seeding | Synthetic scenarios, audio manifest, graph/resources, approved protocols |
| `tests/` | `tests/` | All (own modules; M1 owns backend/storage/contract tests) | Unit, API, integration, e2e and evaluation tests |
| Scripts | `scripts/` | M1 `seed_db.py`/`validate_data.py`; M2 `generate_scenarios.py`; M3 `build_index.py`; M4 `run_evaluation.py` | Deterministic data preparation and evaluation entry points |

The Stage 1 `visual-mvp/` is intentionally self-contained and is not modified by the
backend work; the full dashboard in `app/` talks to the FastAPI API.

## 3. Layer Architecture

| # | Layer | Components | Primary owner | Responsibility |
|---|---|---|---|---|
| 1 | Presentation | Streamlit `app/`, pages, components | M4 | Operator input, review, visualization; no domain logic; calls API over HTTP only |
| 2 | API | FastAPI routers, transport schemas, dependency providers, error handlers | M1 | HTTP contract, validation, error envelope, correlation IDs, dependency injection |
| 3 | AI processing | `speech`, `nlp`, `llm` | M2 | Audio preprocessing, ASR, normalization, structured extraction |
| 4 | RAG and knowledge | `rag`, embeddings, FAISS, protocol corpus | M3 | Chunking, embedding, top-K retrieval, source metadata |
| 5 | Algorithm and resource optimization | `routing`, `resources` | M4 | Graph, A*, Dijkstra, filtering, ETA, exclusion reasons |
| 6 | Agent orchestration | `agent` | M3 | Allowlisted tools, validated calls, deterministic control flow, draft composition |
| 7 | Safety and human review | `safety` rules + review state machine | M3 (rules) / M1 (API, state transaction, audit) | Deterministic checks, escalation, approval gate enforced in backend |
| 8 | Database and audit storage | `storage` + SQLite | M1 | Schema, repositories, ordered append-only audit events, human reviews |

## 4. High-Level Architecture

```mermaid
flowchart TB
    subgraph P[Presentation Layer]
        UI[Streamlit Dashboard app/]
    end
    subgraph A[API Layer]
        API[FastAPI src/triage/api]
    end
    subgraph AI[AI Processing Layer]
        ASR[speech: ASR + audio]
        NLP[nlp: extraction]
        LLM[llm: provider-neutral client]
    end
    subgraph K[Knowledge Layer]
        RAG[rag: chunk, embed, FAISS retrieve]
        CORP[(data/protocols)]
    end
    subgraph R[Algorithm and Resource Layer]
        ROUTE[routing: graph, A*, Dijkstra]
        RES[resources: ambulance/hospital filters]
    end
    subgraph O[Orchestration]
        AGENT[agent: tools + orchestration]
    end
    subgraph S[Safety and Review]
        SAFE[safety: rules + escalation]
        REVIEW[review gate: API endpoints + storage transaction]
    end
    subgraph D[Storage]
        STORE[storage: repositories + audit]
        DB[(SQLite)]
        IDX[(FAISS index files)]
    end

    UI -->|HTTP JSON| API
    API -->|process / recompute| AGENT
    API -->|case, review, audit access| STORE
    API -->|approve/reject only from pending_review| REVIEW
    AGENT --> ASR
    AGENT --> NLP
    AGENT --> RAG
    AGENT --> ROUTE
    AGENT --> RES
    AGENT --> SAFE
    AGENT -->|persist recommendation + audit events| STORE
    SAFE -.->|flags + escalation; never approval| REVIEW
    REVIEW -->|append-only audit + review rows| STORE
    NLP --> LLM
    RAG --> IDX
    RAG --> CORP
    STORE --> DB
```

## 5. Detailed Component Architecture

```mermaid
flowchart LR
    subgraph api[src/triage/api - M1]
        APPF[create_app + deps]
        ER[emergency router]
        RR[resources router]
        RRV[reviews router]
        AR[audit router]
        EVR[evaluation router]
    end
    subgraph core[src/triage/core - M1 shared]
        MODELS[enums + Pydantic models]
        EXC[domain exceptions]
        PROTO[service protocols]
    end
    subgraph storage[src/triage/storage - M1]
        STORE[repositories + review transaction]
        AUDIT["AuditRepository: append / list"]
        DBL[db helpers + schema.sql]
        DB[(SQLite)]
    end
    subgraph speech[src/triage/speech - M2]
        PRE[audio preprocess]
        WSP[ASR adapter]
    end
    subgraph nlp[src/triage/nlp - M2]
        NORM[Bangla normalize]
        REGEX[regex extractor]
        EXTS[structured extractor]
    end
    subgraph llm[src/triage/llm - M2]
        CLIENT[LLMClient protocol]
        PROVIDER[provider adapter]
    end
    subgraph rag[src/triage/rag - M3]
        CHUNK[chunker]
        EMB[embedder]
        STORE_IDX[FAISS store]
        RETR[retriever]
    end
    subgraph routing[src/triage/routing + resources - M4]
        GRAPH[graph model]
        ASTAR[A*]
        DIJK[Dijkstra]
        AMB[ambulance service]
        HOSP[hospital service]
    end
    subgraph agent[src/triage/agent - M3]
        ORCH[orchestrator + tool registry]
    end
    subgraph safety[src/triage/safety - M3]
        RULES[rule engine + escalation]
    end
    subgraph eval[evaluation]
        RUNNER[runner M4]
        METRICS[metric functions M2/M3/M4]
    end

    APPF --> ER & RR & RRV & AR & EVR
    ER --> ORCH
    ER --> STORE
    RR --> STORE
    RRV --> STORE
    AR --> AUDIT
    EVR --> RUNNER
    ORCH --> WSP & EXTS & RETR & AMB & HOSP & RULES
    ORCH --> STORE
    ORCH --> AUDIT
    WSP --> PRE
    EXTS --> NORM & REGEX & CLIENT
    CLIENT --> PROVIDER
    RETR --> EMB & STORE_IDX
    STORE_IDX --> CHUNK
    AMB --> ASTAR
    HOSP --> ASTAR
    ASTAR --> GRAPH
    DIJK --> GRAPH
    STORE --> DBL
    AUDIT --> DBL
    DBL --> DB
    RUNNER --> METRICS
    APPF --> MODELS & EXC & PROTO
```

```text
Component ownership by team member:

- M1 owns api/, storage/, config/, core/ (shared), seed/validation scripts and their
  tests. API routers depend only on injected protocols (orchestrator, repositories,
  resource services) and never construct concrete AI adapters.
- M2 owns speech/, nlp/, llm/ and their evaluation metric functions.
- M3 owns rag/, agent/, safety/ and their evaluation metric functions.
- M4 owns routing/, resources/, app/ dashboard, the evaluation runner and graph /
  resource fixtures.
- Review routes use the storage review transaction to validate `pending_review`,
  persist the review, update case/recommendation state and append audit events;
  they do not call the orchestrator or any model. The orchestrator cannot write
  `approved` or `rejected`.
- Tests replace every external dependency with fakes from `tests/fakes.py` and use a
  temporary SQLite database; no network call is needed for the default test suite.
```

## 6. Data Flow Diagram (Level 1)

```mermaid
flowchart LR
    OP([Operator]) -->|text or audio| P1[1.0 Intake and validate]
    P1 -->|case record| D1[(D1 Cases)]
    P1 -->|audio reference| P2[2.0 ASR]
    P2 -->|transcript + metadata| P3[3.0 Normalize and extract]
    P1 -->|text| P3
    P3 -->|fields| D2[(D2 Patient info)]
    P3 -->|fields| P4[4.0 Retrieve protocols]
    D3[(D3 Protocol chunks + FAISS)] --> P4
    P4 -->|sources| P5[5.0 Agent orchestration]
    P3 -->|fields| P5
    P5 -->|location + graph| P6[6.0 Route and filter resources]
    D4[(D4 Ambulances)] --> P6
    D5[(D5 Hospitals)] --> P6
    D6[(D6 Road graph)] --> P6
    P6 -->|routes + candidates + exclusions| P5
    P5 -->|draft| P7[7.0 Safety validation]
    P7 -->|flags + requires_review| P8[8.0 Human review]
    P5 -->|recommendation + audit events| D7[(D7 Recommendations, reviews + audit log)]
    OP -->|approve or reject| P8
    P8 -->|decision + audit events| D7
    P8 -->|status update| D1
    P8 -->|result| OP
```

Notes:

- Process 1 creates the case in `received`; the orchestrator (process 5) runs the
  pipeline and drives the case toward `pending_review` or `failed`.
- The human review process (8) is the only path that changes a case to `approved` or
  `rejected`; it writes the review, status and audit events in one transaction.
- D7 groups the recommendation/review/audit tables; detailed columns and constraints
  are owned by `07_DATABASE_DESIGN.md`. D3 and D6 represent local files/graph data
  loaded through the respective module interfaces, not direct API access.

## 7. Emergency Processing Sequence

```mermaid
sequenceDiagram
    actor Op as Operator
    participant UI as Streamlit UI
    participant API as FastAPI routes
    participant Repo as Repositories and Audit
    participant Orch as Agent Orchestrator
    participant ASR as ASR adapter
    participant NLP as Extractor
    participant RAG as Retriever
    participant Res as Routing and Resources
    participant Safe as Safety Validator
    participant DB as SQLite

    Op->>UI: Submit text or audio
    UI->>API: POST /api/emergency/text (or /audio)
    API->>Repo: create case (status=received)
    Repo->>DB: INSERT emergency_cases
    API->>Orch: process(case)
    alt audio
        Orch->>ASR: transcribe validated audio
        ASR-->>Orch: TranscriptResult
    end
    Orch->>NLP: extract(text or transcript)
    NLP-->>Orch: PatientFields + missing_fields
    Orch->>RAG: retrieve(query, top_k)
    RAG-->>Orch: RetrievedChunk[]
    Orch->>Res: filter ambulances + route (A*, Dijkstra)
    Res-->>Orch: AmbulanceRecommendation + excluded
    Orch->>Res: filter + rank hospitals
    Res-->>Orch: HospitalRecommendation + excluded
    Orch->>Safe: validate(draft, retrieved_ids, tool_resource_ids)
    Safe-->>Orch: SafetyResult (flags, requires_review)
    Orch->>Repo: persist fields/transcript/recommendation + audit events
    Repo->>DB: transaction
    Orch-->>API: OrchestrationResult (status=pending_review or failed)
    API-->>UI: 201 case summary (requires_human_review=true)
    Op->>UI: Approve or Reject
    UI->>API: POST /api/reviews/{case_id}/approve or /reject
    API->>Repo: review transition transaction
    Repo->>DB: verify pending_review, insert review, update status, append audit
    Repo-->>API: ReviewDecision + updated status
    API-->>UI: 200 updated case + review record
```

The target sequence follows the orchestration order in
[INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md#6-orchestration-order-contract):
the orchestrator emits the pipeline audit events and always returns
`pending_review` or `failed`; review endpoints never call the orchestrator or an LLM.
Audio upload ownership is recorded as open decision OD-01 in section 12.

## 8. Agent Tool Orchestration

```mermaid
sequenceDiagram
    participant A as Agent Orchestrator
    participant T as Tool Registry
    participant E as extract_fields
    participant R as retrieve_protocols
    participant V as find_available_ambulances
    participant H as recommend_hospitals
    participant S as SafetyValidator

    A->>T: validate tool name and args
    T-->>A: schema ok / rejected
    A->>E: run(transcript)
    E-->>A: PatientFields
    A->>R: run(query, top_k)
    R-->>A: RetrievedChunk[]
    A->>V: run(location_node)
    V-->>A: AmbulanceCandidate[] + excluded
    A->>H: run(location_node, fields)
    H-->>A: HospitalRanking + excluded
    A->>S: validate(composed draft)
    S-->>A: SafetyResult (flags, requires_review, blocked)
```

Rules shown in the diagram are the target design:

- The LLM may only propose text fields and select from tool-returned IDs.
- Tool inputs are validated by Pydantic before execution.
- Route costs, availability and eligibility come only from deterministic code.
- Invalid tool calls are rejected and logged.

Member 1 integration boundary for tools:

- Tool implementations belong to their module owners (M2, M3, M4); repositories and
  audit persistence belong to M1. The orchestrator receives dependencies through its
  constructor and never imports concrete FastAPI, Streamlit or SQLite code.
- The default deterministic orchestration path records audit events through the
  injected `AuditRepository`; it does not rely on the LLM to call an audit tool. If
  `record_audit` is exposed as an allowlisted tool per
  [13_AI_AGENT_DESIGN.md](13_AI_AGENT_DESIGN.md), it accepts only a validated
  `AuditEvent` and calls `AuditRepository.append`, preserving the same append-only
  ordering rules.
- Required hospital facilities and other safety rules come from deterministic
  configuration/code, never from LLM text.

## 9. Database ERD (Target)

```mermaid
erDiagram
    EMERGENCY_CASES ||--o| PATIENT_INFORMATION : has
    EMERGENCY_CASES ||--o{ ROUTES : has
    EMERGENCY_CASES ||--o{ RECOMMENDATIONS : produces
    EMERGENCY_CASES ||--o{ AUDIT_LOGS : records
    EMERGENCY_CASES ||--o{ HUMAN_REVIEWS : reviewed_by
    ROAD_NODES ||--o{ ROAD_EDGES : source
    ROAD_NODES ||--o{ ROAD_EDGES : target
    ROAD_NODES ||--o{ PATIENT_INFORMATION : location_node
    ROAD_NODES ||--o{ AMBULANCES : base_node
    ROAD_NODES ||--o| HOSPITALS : located_at
    ROAD_NODES ||--o{ ROUTES : origin
    ROAD_NODES ||--o{ ROUTES : destination
    AMBULANCES ||--o{ ROUTES : assigned_to
    AMBULANCES ||--o{ RECOMMENDATIONS : selected_ambulance
    HOSPITALS ||--o{ HOSPITAL_FACILITIES : offers
    HOSPITALS ||--o{ RECOMMENDATION_HOSPITALS : candidate
    HOSPITALS ||--o{ RECOMMENDATIONS : selected_hospital
    RECOMMENDATIONS ||--o{ RECOMMENDATION_HOSPITALS : ranks
    RECOMMENDATIONS ||--o{ RECOMMENDATION_SOURCES : cites
    PROTOCOL_DOCUMENTS ||--o{ PROTOCOL_CHUNKS : contains
    PROTOCOL_CHUNKS ||--o{ RECOMMENDATION_SOURCES : cited_in

    EMERGENCY_CASES {
        TEXT case_id PK
        TEXT input_type
        TEXT status
        TEXT raw_text
        TEXT audio_ref
        TEXT transcript
        TEXT transcript_edited
        TEXT asr_metadata_json
        TEXT created_at
        TEXT updated_at
    }
    PATIENT_INFORMATION {
        TEXT case_id PK,FK
        TEXT location_text
        TEXT location_node_id FK
        TEXT symptoms_json
        INTEGER age_years
        TEXT consciousness
        TEXT breathing
        TEXT missing_fields_json
        TEXT extraction_method
        REAL confidence
        TEXT updated_at
    }
    AMBULANCES {
        TEXT ambulance_id PK
        TEXT call_sign
        TEXT status
        TEXT node_id FK
        TEXT vehicle_type
        INTEGER crew_count
        REAL speed_kmph
        TEXT equipment_json
        INTEGER fuel_pct
    }
    HOSPITALS {
        TEXT hospital_id PK
        TEXT name
        TEXT node_id FK
        INTEGER ed_active
        INTEGER capacity
        INTEGER ed_beds_free
        TEXT status
        REAL latitude
        REAL longitude
        TEXT notes
    }
    HOSPITAL_FACILITIES {
        TEXT hospital_id PK,FK
        TEXT facility_name PK
        INTEGER available
    }
    ROAD_NODES {
        TEXT node_id PK
        TEXT name
        TEXT area
        REAL latitude
        REAL longitude
    }
    ROAD_EDGES {
        INTEGER edge_id PK
        TEXT source_node_id FK
        TEXT target_node_id FK
        REAL distance_km
        REAL travel_time_min
        INTEGER bidirectional
        TEXT street_name
    }
    ROUTES {
        TEXT route_id PK
        TEXT case_id FK
        TEXT algorithm
        TEXT origin_node_id FK
        TEXT destination_node_id FK
        TEXT path_nodes_json
        REAL cost_min
        REAL distance_km
        INTEGER explored_nodes
        REAL runtime_ms
        TEXT ambulance_id FK
        INTEGER found
    }
    RECOMMENDATIONS {
        TEXT recommendation_id PK
        TEXT case_id FK
        TEXT status
        TEXT summary
        TEXT selected_ambulance_id FK
        TEXT selected_hospital_id FK
        TEXT reasons_json
        TEXT flags_json
        TEXT model_info_json
        TEXT created_at
        TEXT updated_at
    }
    RECOMMENDATION_HOSPITALS {
        TEXT recommendation_id PK,FK
        TEXT hospital_id PK,FK
        INTEGER rank
        REAL estimated_cost_min
        INTEGER eligible
        TEXT reason
    }
    PROTOCOL_DOCUMENTS {
        TEXT doc_id PK
        TEXT title
        TEXT source_name
        TEXT source_url
        TEXT approval_status
        TEXT checksum
        TEXT added_at
        TEXT notes
    }
    PROTOCOL_CHUNKS {
        TEXT chunk_id PK
        TEXT doc_id FK
        INTEGER chunk_index
        TEXT text
        INTEGER token_count
        TEXT metadata_json
    }
    RECOMMENDATION_SOURCES {
        TEXT recommendation_id PK,FK
        TEXT chunk_id PK,FK
        REAL similarity_score
        INTEGER rank
        TEXT cited_text
    }
    AUDIT_LOGS {
        TEXT audit_id PK
        TEXT case_id FK
        INTEGER seq
        TEXT event_type
        TEXT actor
        TEXT payload_json
        TEXT correlation_id
        TEXT created_at
    }
    HUMAN_REVIEWS {
        TEXT review_id PK
        TEXT case_id FK
        TEXT decision
        TEXT reviewer
        TEXT notes
        TEXT decided_at
    }
```

This ERD is consistent with the target table specifications in
[07_DATABASE_DESIGN.md](07_DATABASE_DESIGN.md); the detailed document remains
authoritative for column constraints, indexes and the final DDL in M1-04. Notes:

- `AUDIT_LOGS.case_id` is nullable for system events; per-case ordering is enforced
  by `UNIQUE (case_id, seq)` with the next sequence assigned atomically in the
  repository transaction.
- `HUMAN_REVIEWS` is written only through the review state-transition transaction;
  at most one decision per case is the target rule (transactional guard plus a
  database uniqueness decision in M1-04, see open decision OD-05).
- Selected ambulance/hospital columns in `RECOMMENDATIONS` are nullable until a
  recommendation selects an eligible resource; exclusions and reasons are stored in
  the recommendation JSON and `RECOMMENDATION_HOSPITALS` rows.
- The `age_years` constraint mismatch between `INTERFACE_AGREEMENT.md` and
  `07_DATABASE_DESIGN.md` is recorded as open decision OD-03 and must be resolved
  before M1-04 DDL is frozen.

## 10. Team Module Integration

```mermaid
flowchart LR
    subgraph M1[Member 1: Architecture, Backend, DB, Data]
        API1[api/ + core/ + config/]
        DB1[storage/ SQLite + audit]
        DATA1[data/ fixtures + validation]
    end
    subgraph M2[Member 2: ASR, NLP, Extraction]
        SP2[speech/]
        NL2[nlp/ + llm/ extraction]
        EV2[evaluation/asr_metrics.py, extraction_metrics.py]
    end
    subgraph M3[Member 3: RAG, Agent, Safety]
        RG3[rag/]
        AG3[agent/]
        SF3[safety/]
    end
    subgraph M4[Member 4: Algorithms, Resources, UI, Eval]
        RT4[routing/ + resources/]
        UI4[app/ Streamlit]
        EV4[evaluation runner + dashboard]
    end

    M1 -->|contracts, API, repos| M3
    M1 -->|contracts, DB| M4
    M2 -->|PatientFields, ASR service| M3
    M2 -->|metrics funcs| M4
    M3 -->|tool interfaces| M4
    M4 -->|routing/resource tools| M3
    M4 -->|HTTP client| M1
```

Shared contract files (`src/triage/core/`, `src/triage/config/`) require two reviews.
Each member owns their module directories and tests. Cross-module calls go through
the interfaces in [INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md).

Integration boundary rules for Member 1:

- `src/triage/api/main.py` composes the app with injected dependencies; it does not
  import concrete model providers, ASR engines, embedding/FAISS code, routing
  implementations or the Streamlit app.
- `src/triage/api/routes/*` depend on service/repository protocols and validate
  transport schemas. They do not contain extraction, retrieval, routing, safety or
  SQL logic.
- `src/triage/storage/` owns SQLite access and exposes repository protocols in
  `storage/contracts.py`; `core/` and `config/` have no I/O.
- Member 1 owns validation, seeding, contract/storage/API tests and the error
  envelope; module owners supply fakes and their own module tests, then integrate
  concrete adapters behind the same interfaces.
- The database stores validated/serialized contract data; repositories never accept
  arbitrary dictionaries from HTTP requests.

## 11. Failure Boundaries

| Boundary | Failure | Required system behaviour |
|---|---|---|
| Upload | Invalid type/size | 4xx typed error; no file retained |
| ASR | Model fails or low confidence | Case flagged; operator can edit or retry |
| Extraction | Invalid schema / unknown fields | Reject output; fall back to regex or mark missing |
| Retrieval | Index missing / no results | Continue with explicit "no sources"; no fabricated citation |
| Routing | No path | Return no-path; do not recommend unreachable resource |
| Resources | None eligible | Recommend none; show exclusion reasons; escalate |
| Agent | Invalid tool call | Reject tool call; log; escalate |
| Safety | Any rule fails | Block auto-completion; require review |
| Review | Invalid transition / duplicate decision | Return typed 409 conflict; leave status unchanged; no second review row |
| Audit | Append/persistence failure | Fail closed; do not report success or state change as committed |
| API | Unexpected exception | Safe 500 `internal_error` envelope with correlation ID; no stack traces, keys, prompts or SQL |
| Unknown fields | Missing or uncertain value | Preserve `None`/`unknown`/`[]`; list in `missing_fields`; require review |
| UI/API | API unavailable | Show error state; never show mock values as measured |

## 12. Open Decisions and Cross-Member Confirmations

These items were identified during the M1-01 audit. They are recorded here and in
[`TEAM_MEMBER_1_INITIAL_ASSESSMENT.md`](TEAM_MEMBER_1_INITIAL_ASSESSMENT.md); they
are not silently resolved or used to alter another owner's contract without review.

| ID | Open item | Affected owners | Needed before |
|---|---|---|---|
| OD-01 | Audio upload ownership: `09_ASR_IMPLEMENTATION.md` section 6 describes the API calling injected `ASRService`, while `INTERFACE_AGREEMENT.md`, `13_AI_AGENT_DESIGN.md` and `18_INTEGRATION_GUIDE.md` put transcription inside `Orchestrator.process` via the `transcribe_audio` tool. Also decide audio failure semantics (503 with failed case + `case_id` vs 503 without a case). | M1, M2, M3 | M1-08 tests and implementation |
| OD-02 | Contract signature/naming drift: `CaseRepository.save_fields` parameters, `AmbulanceRecommendation` fields, `ReviewDecisionModel` vs `ReviewDecision`, `AmbulanceService.recommend` optional arguments. Ratify one canonical form in `INTERFACE_AGREEMENT.md` and `18_INTEGRATION_GUIDE.md`. | All | Freezing M1-02 models/protocols |
| OD-03 | Age constraint mismatch: contract allows `age_years=0`, SQL sketch requires `> 0`. Decide whether age 0 is valid and align contract, CHECK, and tests. | M1, M2 | M1-04 schema and M1-02 contract tests |
| OD-04 | Full settings surface and `.env.example`: agree names/defaults for `top_k`, `max_upload_mb`, `max_audio_seconds`, `api_base_url`, `allow_llm_explanation`, index/protocol paths and timeout values. | M1, M2, M3, M4 | M1-03 implementation |
| OD-05 | One review per case: decide whether to enforce at DB level (`UNIQUE(case_id)` on `human_reviews`) in addition to transactional state checks. | M1 | M1-04 DDL and M1-05 repository tests |
| OD-06 | Evaluation summary artifact path and JSON schema consumed by `GET /api/evaluation/summary`; repository must not expose raw filesystem paths. | M1, M4 | M1-10 endpoint |
| OD-07 | Full-system fixture formats and delivery schedule for scenario JSONL, resource/graph CSVs and protocol provenance; confirm `validate_data.py` rules and `seed_db.py` inputs. | All | M1-04/M1-06 |
| OD-08 | Supported local Python environment (project declares `>=3.10,<3.13`; current workspace `.venv` is an unusable 3.14.5 environment) and full dependency installation for running tests. | All | M1-02 verification |
| OD-09 | `schema_version` table primary key/uniqueness and migration/versioning convention in `schema.sql`. | M1 | M1-04 DDL |

M1-04 provisional resolutions (implemented and tested; pending team confirmation):

- `OD-03`: SQLite `patient_information.age_years` accepts `0..120`, matching the
  core contract, instead of the earlier `> 0` sketch.
- `OD-05`: `human_reviews.case_id` is `UNIQUE`, enforcing at most one decision per
  case at the database level in addition to the review transaction.
- `OD-07`: `scripts/seed_db.py` accepts the documented graph CSVs plus optional
  `protocols/provenance.json`; actual fixture delivery remains with M2/M3/M4.
- `OD-09`: `schema_version(version INTEGER PRIMARY KEY, applied_at TEXT)` with
  version 1 inserted idempotently by `schema.sql`; `get_schema_version` reads it.

M1-05 implementation note: repository methods use parameterized SQL and short-lived
connections; `SQLiteAuditRepository.append` assigns per-case `seq` under
`BEGIN IMMEDIATE`; `SQLiteCaseRepository.set_status` rejects `approved`/`rejected`
outcomes, and only `SQLiteReviewRepository.record_decision` performs those
transitions atomically with review insertion and audit event; terminal cases cannot
be edited.

M1-07..M1-12 implementation note: `create_app` wires settings, orchestrator,
repositories, routers, lifespan schema init, correlation middleware and the common
error envelope. All documented HTTP routes are implemented and covered by offline
tests with `FakeOrchestrator` and temporary SQLite; review/audit/state transitions
are enforced server-side. Audio uploads validate type/size, use generated temporary
names and delegate transcription to the orchestrator (provisional OD-01; duration
and real ASR behavior remain M2/M3 integration). The default module-level app
starts safely with a 503-only orchestrator placeholder so no fake success is shown;
real M2/M3/M4 adapters, dashboard and measured evaluation remain pending.

No full-system implementation or benchmark result is claimed by this document until
the corresponding subtask is implemented and verified.
