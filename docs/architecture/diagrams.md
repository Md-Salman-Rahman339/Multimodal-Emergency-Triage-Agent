# Architecture Diagrams

All diagrams describe the **planned** academic simulation. They do not imply that these components are implemented or deployed.

## Layered Architecture

```mermaid
flowchart TB
  OP[User / operator] --> PRES[Presentation: planned Streamlit]
  PRES --> API[API: planned FastAPI]
  API --> ORCH[Constrained agent orchestration]
  ORCH --> ASR[Speech adapter: pretrained faster-whisper]
  ORCH --> NLP[Extraction and Pydantic contracts]
  ORCH --> RAG[Retriever: embeddings + FAISS]
  ORCH --> ALG[Deterministic algorithm engine]
  ALG --> ROUTE[A* and Dijkstra on synthetic graph]
  ALG --> FILTER[Ambulance/hospital constraints]
  ORCH --> SAFE[Safety validation and human-review gate]
  API --> STORE[Planned SQLite and audit repository]
  RAG --> META[Source metadata and corpus version]
  RAG --> INDEX[Rebuildable local FAISS index]
  SAFE --> PRES
```

## End-to-End Sequence

```mermaid
sequenceDiagram
  actor Operator
  participant UI as Streamlit (planned)
  participant API as FastAPI (planned)
  participant Agent as Orchestrator (planned)
  participant ASR as ASR/Extraction tools
  participant RAG as Retriever
  participant Algo as Deterministic algorithms
  participant Safety as Safety/review gate
  participant DB as SQLite/audit (planned)
  Operator->>UI: Submit synthetic Bangla text or audio
  UI->>API: POST text/audio
  API->>Agent: Validated case request
  opt Audio input
    Agent->>ASR: Transcribe validated audio
    ASR-->>Agent: Transcript or explicit failure
  end
  Agent->>ASR: Extract structured fields
  ASR-->>Agent: Validated fields and unknowns
  Agent->>RAG: Retrieve approved references
  RAG-->>Agent: Cited chunks or no evidence
  Agent->>Algo: Filter resources and calculate routes
  Algo-->>Agent: Deterministic paths, costs, eligibility
  Agent->>Safety: Validate draft and escalation rules
  Safety->>DB: Save pending draft and audit event
  Safety-->>UI: Draft, warnings, and pending review
  Operator->>UI: Approve or reject with reason
  UI->>API: Review decision
  API->>DB: Persist review and audit event
  API-->>UI: Updated review state
```

## Use Case

```mermaid
flowchart LR
  Operator((Operator)) --> Input[Submit Bangla text/audio]
  Operator --> Correct[Review/correct transcript and fields]
  Operator --> Decide[Approve/reject recommendation]
  Student((Student/evaluator)) --> Run[Run synthetic evaluation]
  Input --> Extract[Extract information]
  Extract --> Retrieve[Retrieve cited references]
  Retrieve --> Simulate[Filter simulated resources and route]
  Simulate --> Draft[Create pending recommendation]
  Draft --> Decide
  Decide --> Audit[Write audit event]
  Run --> Metrics[Report measured metrics]
```

## Data Flow

```mermaid
flowchart LR
  A[Bangla text/audio] --> B[Validation and ASR]
  B --> C[Editable transcript]
  C --> D[Structured extraction]
  D --> E[Pydantic validation and missing fields]
  C --> F[Query embedding]
  F --> G[FAISS top-K]
  G --> H[Source metadata]
  E --> I[Constrained orchestrator]
  H --> I
  I --> J[Availability and eligibility filters]
  J --> K[A*/Dijkstra on weighted graph]
  K --> L[Safety gate]
  L --> M[Human review]
  M --> N[SQLite case/review/audit]
```

## Proposed Entity Relationship

```mermaid
erDiagram
  EMERGENCY_CASES ||--o| PATIENT_INFORMATION : has
  EMERGENCY_CASES ||--o{ ROUTES : records
  EMERGENCY_CASES ||--o{ RECOMMENDATIONS : drafts
  EMERGENCY_CASES ||--o{ AUDIT_LOGS : records
  EMERGENCY_CASES ||--o{ HUMAN_REVIEWS : reviewed
  HOSPITALS ||--o{ HOSPITAL_FACILITIES : provides
  ROAD_NODES ||--o{ AMBULANCES : hosts
  ROAD_NODES ||--o{ HOSPITALS : hosts
  ROAD_NODES ||--o{ ROAD_EDGES : starts
  ROAD_NODES ||--o{ ROAD_EDGES : ends
  RECOMMENDATIONS ||--o{ RECOMMENDATION_SOURCES : cites
  PROTOCOL_DOCUMENTS ||--o{ RECOMMENDATION_SOURCES : supports
```

Field-level proposals and constraints are in [data and database design](../data-and-database.md).

## Local Deployment View

```mermaid
flowchart TB
  Browser[Operator browser]
  subgraph LocalMachine[Student development machine]
    UI[Streamlit process]
    API[FastAPI/Uvicorn process]
    APP[Python triage package]
    DB[(SQLite file, ignored)]
    FAISS[(Local FAISS index, rebuildable/ignored)]
    CACHE[Local model cache, ignored]
  end
  MODEL[Optional external LLM provider TBD]
  Browser --> UI
  UI --> API
  API --> APP
  APP --> DB
  APP --> FAISS
  APP --> CACHE
  APP -. optional provider call .-> MODEL
```

No deployment manifest, running service, authentication design, or production hosting target currently exists. The initial local setup should not require Docker or Kubernetes.