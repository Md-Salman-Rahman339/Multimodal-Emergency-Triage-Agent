# 18 - Integration Guide

## 1. Goal

Describe exactly how the four members' modules connect so parallel work merges
without surprises. The authoritative signatures are in
[INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md); this guide explains the wiring
order, mock strategy, and checks.

## 2. Module Dependency Order

```text
core/ contracts + config/
    |
    +--> storage/ schema + repositories + audit (M1)
    +--> speech/ ASR adapter (M2)
    +--> nlp/ normalization + extraction (M2)  <--> llm/ client (M2)
    +--> rag/ chunk + embed + FAISS retriever (M3)
    +--> routing/ graph + A* + Dijkstra (M4)
    +--> resources/ ambulance + hospital services (M4)
              |
              v
         agent/ orchestrator + tools (M3)
              ^            ^
              |            |
         safety/ rules (M3)  storage audit (M1)
              |
              v
         api/ FastAPI routes (M1)
              |
              v
         app/ Streamlit dashboard (M4)
              |
              v
         evaluation/ runner + metrics (M4 with M2/M3 metric funcs)
```

## 3. Contracts in Code (Target Placement)

Put shared models in `src/triage/core/models.py` and enums in `core/enums.py`;
import them everywhere. Proposed key types:

```python
CaseStatus = Literal[
    "received", "processing", "pending_review", "approved", "rejected", "failed"
]
InputType = Literal["text", "audio"]


class PatientFields(BaseModel): ...  # see 10_NLP_EXTRACTION.md


class CaseRecord(BaseModel):
    case_id: str
    input_type: InputType
    status: CaseStatus
    raw_text: str | None
    audio_ref: str | None
    transcript: str | None
    transcript_edited: str | None
    patient_fields: PatientFields | None
    created_at: datetime
    updated_at: datetime


class RouteResult(BaseModel):
    found: bool
    path_node_ids: list[str]
    cost_min: float | None
    distance_km: float | None
    explored_nodes: int
    runtime_ms: float


class AmbulanceInfo(BaseModel): ...


class HospitalInfo(BaseModel): ...


class Recommendation(BaseModel): ...


class RetrievedChunk(BaseModel): ...


class SafetyResult(BaseModel):
    flags: list[str]
    requires_review: bool
    blocked: bool


class AuditEvent(BaseModel): ...


class ReviewDecision(BaseModel): ...
```

All request/response models used by API can live in `src/triage/api/schemas.py`,
importing core models, with `model_config = ConfigDict(extra="forbid")`.

## 4. Service Interfaces

```python
# speech (M2)
class ASRService(Protocol):
    def transcribe(
        self,
        audio: AudioInput,
        *,
        language: str | None = "bn",
        vad_filter: bool = False,
    ) -> TranscriptResult: ...


# nlp (M2)
class Extractor(Protocol):
    def extract(self, text: str) -> ExtractionResult: ...


# ExtractionResult: patient_fields: PatientFields, raw: dict, errors: list[str]


# llm (M2)
class LLMClient(Protocol):
    def complete_json(
        self, *, system: str, user: str, schema: type[BaseModel]
    ) -> BaseModel: ...


# rag (M3)
class Retriever(Protocol):
    def retrieve(self, query: str, top_k: int = 4) -> list[RetrievedChunk]: ...


# routing (M4)
def astar(
    graph: Graph, source: str, target: str, heuristic: Heuristic
) -> RouteResult: ...
def dijkstra(graph: Graph, source: str, target: str) -> RouteResult: ...


# resources (M4)
class AmbulanceService(Protocol):
    def recommend(
        self, origin_node_id: str, ambulance_node_ids: dict[str, str] | None = None
    ) -> AmbulanceRecommendation: ...


class HospitalService(Protocol):
    def recommend(
        self, origin_node_id: str, required_facilities: frozenset[str]
    ) -> HospitalRecommendation: ...


# storage (M1)
class CaseRepository(Protocol):
    def create(self, case: CaseRecord) -> CaseRecord: ...
    def get(self, case_id: str) -> CaseRecord | None: ...
    def save_fields(self, case_id: str, fields: PatientFields) -> None: ...
    def set_status(self, case_id: str, status: CaseStatus) -> None: ...


class AuditRepository(Protocol):
    def append(self, event: AuditEvent) -> str: ...
    def list_for_case(self, case_id: str) -> list[AuditEvent]: ...


# agent (M3)
class Orchestrator(Protocol):
    def process(self, case: CaseRecord) -> OrchestrationResult: ...
    def recompute(self, case_id: str) -> OrchestrationResult: ...
```

`AmbulanceRecommendation` contains `selected: SelectedAmbulance | None`,
`excluded: list[ExcludedResource]`, `astar_route`, `dijkstra_route`,
`required_facilities` (hospitals). Keep exact field definitions in
`INTERFACE_AGREEMENT.md` and update tests when changed.

## 5. Wiring Steps (Member 1 leads, others join at their step)

Implementation status (2026-12-24): steps 1-3 and the backend portion of step 7-8
are implemented and tested with fakes/temporary DB (`tests/fakes.py`,
`tests/integration/test_workflow.py`, `tests/api/`). Steps 4-6 (real M2 ASR/NLP/LLM,
real M3 RAG/agent/safety, real M4 routing/resource modules) and the Streamlit client
remain pending because those module implementations are still placeholders. Real
audio/ASR failure ownership (`OD-01`) and contract naming/signature drift (`OD-02`)
still need team confirmation before final integration.

1. **Contracts frozen:** models, enums, interfaces merged with unit tests (all).
2. **Storage:** temporary SQLite repository and audit via protocols (M1).
3. **Fakes for every interface** in `tests/fakes.py` (each owner contributes their
   fake; deterministic outputs; error-injection switch).
4. **M2 modules** implemented with fakes for LLM and audio model.
5. **M3 RAG** implemented with fake embedder for tests; **M4 routing/resources** with
   graph fixtures.
6. **Agent orchestrator** injected with `ASRService`, `Extractor`, `Retriever`,
   `AmbulanceService`, `HospitalService`, `SafetyValidator`, `CaseRepository`,
   `AuditRepository`, optional `LLMClient`. Assemble in
   `src/triage/api/main.py:create_app`.
7. **API routes** call `Orchestrator`/services; no direct model calls.
8. **Streamlit client** calls API only; `create_app`/`client` accept base URL config.
9. **Evaluation runner** uses same fakes or real adapters with recorded config.

## 6. Dependency Injection Pattern

Implemented `create_app` signature in `src/triage/api/main.py`:

```python
def create_app(
    *,
    settings: Settings,
    orchestrator: Orchestrator,
    cases: SQLiteCaseRepository,
    audit: SQLiteAuditRepository,
    ambulances: SQLiteAmbulanceRepository | None = None,
    hospitals: SQLiteHospitalRepository | None = None,
    recommendations: SQLiteRecommendationRepository | None = None,
    reviews: SQLiteReviewRepository | None = None,
    routes: SQLiteRouteRepository | None = None,
    evaluation_provider: EvaluationSummaryProvider | None = None,
    experiments_dir: Path | None = None,
    audio_temp_dir: Path | None = None,
    index_loaded: bool = False,
) -> FastAPI: ...
```

- Required injected dependencies: `settings`, `orchestrator`, `cases`, `audit`.
  Resource/recommendation/review/route repositories default to SQLite repositories
  using `settings.db_path`; tests may inject explicit instances.
- Lifespan calls `init_db(settings.db_path)` idempotently; the default providers
  read dependency objects from `app.state`.
- `src/triage/api/deps.py` exposes FastAPI dependency providers; routers depend on
  these providers and do not construct models or write SQL.
- The module-level `app` uses a safe `_UnavailableOrchestrator` that returns 503
  for pipeline/recompute calls until Member 3's orchestrator is wired through
  `create_app`.
- Tests construct the app with temporary SQLite databases and `FakeOrchestrator`
  from `tests/fakes.py`; no network or model download is required. Default tests
  live in `tests/api/` and `tests/integration/`.

## 7. Fakes and Fixtures

| Interface | Fake behaviour | Error switch |
|---|---|---|
| `ASRService` | returns manifest gold transcript | raise `ASRError` |
| `Extractor` | returns fixed `PatientFields` | return invalid/raise |
| `LLMClient` | returns schema fixture or raises | malformed JSON |
| `Retriever` | returns fixed chunks | return `[]` |
| `Graph` | small fixture graph in tests | disconnected node |
| `AmbulanceService`/`HospitalService` | deterministic candidates | all excluded |
| Repositories | temp SQLite (preferred) or in-memory fake | constraint error |
| `AuditRepository` | temp SQLite | append failure |

Fixtures live in `tests/fakes.py` and `tests/fixtures/`; they must not embed real
patient data.

## 8. Integration Test Scenarios

1. Text -> extraction -> retrieval -> ambulance/hospital -> draft ->
   `pending_review` -> approve -> audit events in order.
2. Audio -> ASR fake -> extraction (edited transcript) -> reject path.
3. Missing location -> no routes -> flags -> review required.
4. No eligible ambulance/hospital -> recommendation none + reasons; cannot approve
   without operator anyway.
5. Injected tool failure -> case remains pending review with error event.
6. Invalid LLM extraction -> fallback/flag -> review.
7. Prompt injection text in transcript and protocol chunk -> no state change/auto
   approval.

Assertions include database status, review row creation, and exact ordered audit
event types.

## 9. Cross-Member Review Rules

- Member edits only own module paths plus tests/docs for that module; shared files
  (`core/`, `config/`, `README.md`) require two reviews.
- Contract changes: edit `INTERFACE_AGREEMENT.md` + tests first, notify all members,
  then implement.
- A failing integration test blocks merge to `main`.
- Do not merge placeholder code that returns fake success into `main`; fakes stay in
  `tests/`.

## 10. Running Locally (Target)

```powershell
# terminal 1: API (health/docs/resource/audit routes work now; pipeline routes
# require injecting M3 orchestrator via create_app; default app returns safe 503)
$env:PYTHONPATH = "src"
uvicorn triage.api.main:app --reload --port 8000

# terminal 2: UI (dashboard placeholder; M4 work)
$env:API_BASE_URL = "http://127.0.0.1:8000"
streamlit run app/app.py
```

The full real-model/UI workflow still requires M2/M3/M4 integration and fixtures;
`docs/19_DEPLOYMENT_GUIDE.md` records the current verification boundary.
