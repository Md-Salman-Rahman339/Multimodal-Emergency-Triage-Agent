# 03 - System Architecture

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

## 2. Path Mapping

The project brief names directories `backend/`, `ai/`, `algorithms/`, `services/`,
`frontend/`. This repository already uses a single installable package under
`src/triage/` plus `app/`. The canonical target layout is:

| Brief path | Repository path (canonical) | Purpose |
|---|---|---|
| `backend/main.py`, `backend/api/` | `src/triage/api/` | FastAPI app factory and routers |
| `backend/config.py` | `src/triage/config/` | Environment settings |
| `backend/schemas/`, `backend/models/` | `src/triage/core/` | Pydantic domain and API contracts |
| `backend/database/` | `src/triage/storage/` | SQLite schema, repositories, audit log |
| `ai/asr/` | `src/triage/speech/` | faster-whisper adapter, audio preprocessing |
| `ai/nlp/`, `ai/extraction/` | `src/triage/nlp/`, `src/triage/llm/` | normalization, regex baseline, LLM extraction |
| `ai/rag/` | `src/triage/rag/` | chunking, embeddings, FAISS retrieval |
| `ai/agent/`, `ai/tools/`, `ai/safety/` | `src/triage/agent/`, `src/triage/safety/` | orchestration, tool interfaces, guardrails |
| `algorithms/astar.py`, `dijkstra.py`, `graph.py` | `src/triage/routing/` | A*, Dijkstra, graph model |
| `services/ambulance_service.py`, `hospital_service.py` | `src/triage/resources/` | deterministic filtering and ranking |
| `ai/evaluation/` | `src/triage/evaluation/` | metrics and runners |
| `frontend/app.py`, `frontend/pages/` | `app/` (full) and `visual-mvp/` (Stage 1) | Streamlit operator dashboard |
| `data/` | `data/` | synthetic scenarios, audio, graph, protocols |
| `tests/` | `tests/` | unit, api, integration, e2e, evaluation tests |

The Stage 1 `visual-mvp/` is intentionally self-contained and is not modified by the
backend work; the full dashboard in `app/` talks to the FastAPI API.

## 3. Layer Architecture

| # | Layer | Components | Responsibility |
|---|---|---|---|
| 1 | Presentation | Streamlit `app/`, pages, components | Operator input, review, visualization; no domain logic |
| 2 | API | FastAPI routers, Pydantic transport schemas | HTTP contract, validation, error envelope, dependency injection |
| 3 | AI processing | speech, nlp, llm | Audio preprocessing, ASR, normalization, extraction |
| 4 | RAG and knowledge | rag, embeddings, FAISS, corpus | Chunking, embedding, top-K retrieval, source metadata |
| 5 | Algorithm and resource optimization | routing, resources | Graph, A*, Dijkstra, filtering, ranking, ETA |
| 6 | Agent orchestration | agent | Tool definitions, validated tool calls, bounded coordination |
| 7 | Safety and human review | safety, review state machine | Deterministic checks, escalation, approval gate |
| 8 | Database and audit storage | storage | SQLite repositories, audit events, human reviews |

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
        REVIEW[human review gate]
    end
    subgraph D[Storage]
        DB[(SQLite + audit log)]
        IDX[(FAISS index files)]
    end

    UI -->|HTTP JSON| API
    API --> AGENT
    AGENT --> ASR
    AGENT --> NLP
    AGENT --> RAG
    AGENT --> ROUTE
    AGENT --> RES
    NLP --> LLM
    RAG --> IDX
    RAG --> CORP
    AGENT --> SAFE
    SAFE --> REVIEW
    REVIEW --> DB
    API --> DB
    ASR --> DB
    ROUTE --> DB
```

## 5. Detailed Component Architecture

```mermaid
flowchart LR
    subgraph api[src/triage/api]
        APPF[app factory]
        ER[emergency router]
        RR[resource router]
        RRV[review router]
        AR[audit router]
        EVR[evaluation router]
    end
    subgraph core[src/triage/core]
        MODELS[Pydantic models/enums]
        EXC[domain exceptions]
    end
    subgraph speech[src/triage/speech]
        PRE[audio preprocess]
        WSP[FasterWhisperAdapter]
    end
    subgraph nlp[src/triage/nlp]
        NORM[Bangla normalize]
        REGEX[regex baseline extractor]
        EXTS[structured extractor]
    end
    subgraph llm[src/triage/llm]
        CLIENT[LLMClient protocol]
        PROVIDER[provider adapter]
        PROMPTS[prompt templates]
    end
    subgraph rag[src/triage/rag]
        CHUNK[chunker]
        EMB[Embedder]
        STORE[FAISSStore]
        RETR[Retriever]
    end
    subgraph routing[src/triage/routing]
        GRAPH[Graph adjacency list]
        ASTAR[astar]
        DIJK[dijkstra]
        HEUR[heuristic]
    end
    subgraph resources[src/triage/resources]
        AMB[ambulance service]
        HOSP[hospital service]
    end
    subgraph agent[src/triage/agent]
        ORCH[Orchestrator]
        TOOLS[allowlisted tools]
    end
    subgraph safety[src/triage/safety]
        RULES[rule engine]
        ESC[escalation policy]
    end
    subgraph storage[src/triage/storage]
        REPO[repositories]
        AUDIT[audit log]
        SCHEMA[schema/migrations]
    end
    subgraph eval[src/triage/evaluation]
        METRICS[metric functions]
        RUNNER[evaluation runner]
    end

    APPF --> ER & RR & RRV & AR & EVR
    ER --> ORCH
    ORCH --> TOOLS
    TOOLS --> WSP & EXTS & RETR & ASTAR & DIJK & AMB & HOSP
    WSP --> PRE
    EXTS --> NORM & REGEX & CLIENT
    CLIENT --> PROVIDER
    RETR --> EMB & STORE
    STORE --> CHUNK
    AMB --> ASTAR
    HOSP --> ASTAR
    ORCH --> RULES
    RULES --> ESC
    ORCH --> REPO
    REPO --> AUDIT & SCHEMA
    EVR --> RUNNER --> METRICS
    APPF --> core
```

## 6. Data Flow Diagram (Level 1)

```mermaid
flowchart LR
    OP([Operator]) -->|text or audio| P1[1.0 Intake and validate]
    P1 -->|case_id| D1[(D1 Cases)]
    P1 -->|audio| P2[2.0 ASR]
    P2 -->|transcript| P3[3.0 Normalize and extract]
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
    P6 -->|routes + candidates| P5
    P5 -->|draft| P7[7.0 Safety validation]
    P7 -->|flags| P8[8.0 Human review]
    OP -->|approve or reject| P8
    P8 --> D7[(D7 Audit log and reviews)]
    P8 -->|result| OP
```

## 7. Emergency Processing Sequence

```mermaid
sequenceDiagram
    actor Op as Operator
    participant UI as Streamlit
    participant API as FastAPI
    participant Orch as Agent Orchestrator
    participant ASR as ASR Adapter
    participant NLP as Extractor
    participant RAG as Retriever
    participant Res as Resources/Routing
    participant Safe as Safety
    participant DB as SQLite

    Op->>UI: Submit text/audio
    UI->>API: POST /api/emergency/text (or /audio)
    API->>DB: create case (received)
    API->>Orch: process(case)
    alt audio
        Orch->>ASR: transcribe(audio)
        ASR-->>Orch: transcript
    end
    Orch->>NLP: extract(text)
    NLP-->>Orch: fields + missing_fields
    Orch->>RAG: retrieve(query, k)
    RAG-->>Orch: chunks + sources
    Orch->>Res: filter ambulances + route (A*, Dijkstra)
    Res-->>Orch: ambulance, route, exclusions
    Orch->>Res: filter + rank hospitals
    Res-->>Orch: hospital ranking + exclusions
    Orch->>Safe: validate(draft)
    Safe-->>Orch: flags + require_review
    Orch->>DB: save recommendation + audit events
    Orch-->>API: pending_review draft
    API-->>UI: case summary
    Op->>UI: Approve / Reject
    UI->>API: POST /api/reviews/{id}/approve or /reject
    API->>DB: update review state + audit event
    API-->>UI: updated state
```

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

## 9. Database ERD (Target)

```mermaid
erDiagram
    EMERGENCY_CASES ||--|| PATIENT_INFORMATION : has
    EMERGENCY_CASES ||--o{ ROUTES : has
    EMERGENCY_CASES ||--o{ RECOMMENDATIONS : produces
    EMERGENCY_CASES ||--o{ AUDIT_LOGS : records
    EMERGENCY_CASES ||--o{ HUMAN_REVIEWS : reviewed_by
    AMBULANCES ||--o{ ROUTES : assigned_to
    HOSPITALS ||--o{ HOSPITAL_FACILITIES : offers
    HOSPITALS ||--o{ RECOMMENDATIONS : candidate_in
    RECOMMENDATIONS ||--o{ RECOMMENDATION_HOSPITALS : ranks
    HOSPITALS ||--o{ RECOMMENDATION_HOSPITALS : referenced
    ROAD_NODES ||--o{ ROAD_EDGES : source
    ROAD_NODES ||--o{ ROAD_EDGES : target
    PROTOCOL_DOCUMENTS ||--o{ PROTOCOL_CHUNKS : chunked_into
    PROTOCOL_CHUNKS ||--o{ RECOMMENDATION_SOURCES : cited_in
    RECOMMENDATIONS ||--o{ RECOMMENDATION_SOURCES : cites
```

Detailed columns and constraints are in [07_DATABASE_DESIGN.md](07_DATABASE_DESIGN.md).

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
| UI/API | API unavailable | Show error state; never show mock values as measured |
