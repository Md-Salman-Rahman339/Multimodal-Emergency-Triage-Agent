# Shared Interface Agreement

Status: **Proposed, to be ratified by all four members before implementation.**
This file is the single source of truth for cross-module contracts. Changes require:
an issue, updated tests, and two reviewer approvals.

## 1. Ownership of Contract Files

| Area | File | Owner | Reviewers |
|---|---|---|---|
| Enums | `src/triage/core/enums.py` | Member 1 | all |
| Models | `src/triage/core/models.py` | Member 1 | all |
| Exceptions | `src/triage/core/exceptions.py` | Member 1 | all |
| Settings | `src/triage/config/settings.py` | Member 1 | all |
| API schemas | `src/triage/api/schemas.py` | Member 1 | module owners |
| Storage protocols | `src/triage/storage/contracts.py` | Member 1 | Member 3 |
| Service protocols | `src/triage/core/protocols.py` (proposal) | Member 1 | all |

## 2. Naming Rules

- IDs are strings (`case_id`, `ambulance_id`, `hospital_id`, `node_id`, `doc_id`,
  `chunk_id`, `audit_id`, `recommendation_id`, `review_id`).
- Timestamps: timezone-aware UTC ISO-8601 in DB/JSON; `datetime` in Python.
- Units in field names: `_min` for minutes, `_km` for kilometers, `_ms` for
  milliseconds, `_years` for age, `_pct` for percent, coordinates `latitude` /
  `longitude`.
- Nullable means unknown/absent, never zero/false default.
- Booleans start with `is_`/`has_`/`requires_`/`found`/`eligible`/`active`.
- No framework types in `core/`.

## 3. Enums

```python
class InputType(str, Enum):
    TEXT = "text"
    AUDIO = "audio"


class CaseStatus(str, Enum):
    RECEIVED = "received"
    PROCESSING = "processing"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class Consciousness(str, Enum):
    CONSCIOUS = "conscious"
    UNCONSCIOUS = "unconscious"
    UNKNOWN = "unknown"


class Breathing(str, Enum):
    NORMAL = "normal"
    DIFFICULT = "difficult"
    ABSENT = "absent"
    UNKNOWN = "unknown"


class ExtractionMethod(str, Enum):
    REGEX = "regex"
    LLM = "llm"
    HYBRID = "hybrid"
    OPERATOR = "operator"


class ReviewDecision(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"


class Algorithm(str, Enum):
    ASTAR = "astar"
    DIJKSTRA = "dijkstra"


class AmbulanceStatus(str, Enum):
    AVAILABLE = "available"
    BUSY = "busy"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class HospitalStatus(str, Enum):
    OPEN = "open"
    DIVERSION = "diversion"
    CLOSED = "closed"


class RecommendationStatus(str, Enum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class VehicleType(str, Enum):
    BASIC = "basic"
    ADVANCED = "advanced"
    CARDIAC = "cardiac"
```

## 4. Core Models (Required Fields)

```python
class PatientFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    location_text: str | None = None
    location_node_id: str | None = None
    reported_symptoms: list[str] = Field(default_factory=list)
    age_years: int | None = Field(default=None, ge=0, le=120)
    consciousness: Consciousness = Consciousness.UNKNOWN
    breathing: Breathing = Breathing.UNKNOWN
    missing_fields: list[str] = Field(default_factory=list)
    extraction_method: ExtractionMethod = ExtractionMethod.REGEX
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class TranscriptSegment(BaseModel):
    start_sec: float = Field(ge=0.0)
    end_sec: float = Field(ge=0.0)
    text: str
    avg_logprob: float | None = None


class TranscriptResult(BaseModel):
    text: str
    language: str | None = None
    language_probability: float | None = None
    duration_sec: float
    runtime_ms: float
    model_name: str
    segments: list[TranscriptSegment] = Field(default_factory=list)
    status: Literal["ok", "empty", "error"]
    error: str | None = None


class CaseRecord(BaseModel):
    case_id: str
    input_type: InputType
    status: CaseStatus
    raw_text: str | None = None
    audio_ref: str | None = None
    transcript: str | None = None
    transcript_edited: str | None = None
    patient_fields: PatientFields | None = None
    asr_metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class RetrievedChunk(BaseModel):
    chunk_id: str
    doc_id: str
    title: str
    source_name: str
    section_path: str | None = None
    text: str
    similarity: float
    rank: int


class RouteResult(BaseModel):
    found: bool
    path_node_ids: list[str]
    cost_min: float | None = None
    distance_km: float | None = None
    explored_nodes: int
    runtime_ms: float


class ExcludedResource(BaseModel):
    resource_id: str
    reason: str


class AmbulanceRecommendation(BaseModel):
    selected_ambulance_id: str | None = None
    selected_route: RouteResult | None = None
    dijkstra_route: RouteResult | None = None
    candidates: list[str] = Field(default_factory=list)
    excluded: list[ExcludedResource] = Field(default_factory=list)


class HospitalCandidate(BaseModel):
    hospital_id: str
    name: str
    rank: int
    estimated_cost_min: float
    route: RouteResult
    reasons: list[str] = Field(default_factory=list)


class HospitalRecommendation(BaseModel):
    required_facilities: list[str] = Field(default_factory=list)
    ranked: list[HospitalCandidate] = Field(default_factory=list)
    excluded: list[ExcludedResource] = Field(default_factory=list)


class RecommendationDraft(BaseModel):
    summary: str
    extracted_fields: PatientFields
    sources: list[RetrievedChunk] = Field(default_factory=list)
    ambulance: AmbulanceRecommendation | None = None
    hospitals: HospitalRecommendation | None = None
    flags: list[str] = Field(default_factory=list)
    requires_human_review: bool = True
    disclaimer: str = "Academic simulation only. Not for real emergencies."


class SafetyResult(BaseModel):
    flags: list[str] = Field(default_factory=list)
    requires_review: bool = True
    blocked: bool = False
    rule_ids: list[str] = Field(default_factory=list)


class AuditEvent(BaseModel):
    audit_id: str | None = None
    case_id: str | None = None
    seq: int | None = None
    event_type: str
    actor: str
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None
    created_at: datetime | None = None


class ReviewDecisionModel(BaseModel):
    review_id: str | None = None
    case_id: str
    decision: ReviewDecision
    reviewer: str
    notes: str | None = None
    decided_at: datetime | None = None


class AmbulanceInfo(BaseModel):
    ambulance_id: str
    call_sign: str
    status: AmbulanceStatus
    node_id: str
    vehicle_type: VehicleType
    crew_count: int = Field(ge=0)
    speed_kmph: float = Field(gt=0.0)
    equipment: list[str] = Field(default_factory=list)
    fuel_pct: int = Field(ge=0, le=100)


class HospitalInfo(BaseModel):
    hospital_id: str
    name: str
    node_id: str
    ed_active: bool
    capacity: int = Field(ge=0)
    ed_beds_free: int = Field(ge=0)
    status: HospitalStatus
    facilities: dict[str, bool] = Field(default_factory=dict)
    latitude: float | None = None
    longitude: float | None = None
    notes: str | None = None


class Recommendation(BaseModel):
    recommendation_id: str
    case_id: str
    status: RecommendationStatus
    summary: str
    selected_ambulance_id: str | None = None
    selected_hospital_id: str | None = None
    reasons: list[str] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    model_info: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
```

Implementation alignment notes (M1-02, 2026-12-24; pending team ratification):

- `PatientFields.missing_fields` is automatically derived from final field values and
  validated if supplied explicitly. Validation errors occur when an explicit list
  does not match the derived missing fields.
- All shared models inherit `extra="forbid"` and non-finite floats are rejected.
- Timestamps must be timezone-aware UTC.
- `RecommendationDraft.requires_human_review` must remain `True`;
  `SafetyResult.blocked=True` requires `SafetyResult.requires_review=True`;
  `OrchestrationResult.status` is limited to `pending_review` or `failed`.
- `RouteResult` enforces path/cost consistency (`found=True` requires path and cost;
  `found=False` requires empty path and null cost/distance). Selected ambulances and
  ranked hospital candidates require found routes; exclusion reasons and IDs are
  non-empty; hospital candidate ranks are unique and ordered.
- Resource/persistence models (`AmbulanceInfo`, `HospitalInfo`, `Recommendation`) and
  the `HospitalStatus`, `RecommendationStatus`, `VehicleType` enums are aligned with
  `07_DATABASE_DESIGN.md` and `15_BACKEND_API_DESIGN.md`.

If a field is missing/changed during implementation, update this section and the
corresponding tests in the same PR.

## 5. Service Function Signatures

```python
# Member 2 - speech
def preprocess_audio(
    data: bytes, filename: str, *, max_mb: int, max_seconds: int
) -> AudioInput: ...


class ASRService(Protocol):
    def transcribe(
        self,
        audio: AudioInput,
        *,
        language: str | None = "bn",
        vad_filter: bool = False,
    ) -> TranscriptResult: ...


# Member 2 - extraction
class Extractor(Protocol):
    def extract(self, text: str) -> ExtractionResult: ...


class ExtractionResult(BaseModel):
    fields: PatientFields
    raw_output: dict[str, Any] | None = None
    errors: list[str] = Field(default_factory=list)


# Member 2 - LLM
class LLMClient(Protocol):
    def complete_json(
        self, *, system: str, user: str, schema: type[BaseModel]
    ) -> BaseModel: ...


# Member 3 - retrieval
class Retriever(Protocol):
    def retrieve(self, query: str, top_k: int = 4) -> list[RetrievedChunk]: ...


# Member 4 - routing (pure functions)
def astar(
    graph: Graph, source: str, target: str, heuristic: Callable[[str, str], float]
) -> RouteResult: ...
def dijkstra(graph: Graph, source: str, target: str) -> RouteResult: ...


# Member 4 - resources
class AmbulanceService(Protocol):
    def recommend(self, origin_node_id: str) -> AmbulanceRecommendation: ...


class HospitalService(Protocol):
    def recommend(
        self, origin_node_id: str, required_facilities: frozenset[str]
    ) -> HospitalRecommendation: ...


# Member 1 - storage
class CaseRepository(Protocol):
    def create(self, case: CaseRecord) -> CaseRecord: ...
    def get(self, case_id: str) -> CaseRecord | None: ...
    def save_fields(
        self, case_id: str, fields: PatientFields, method: ExtractionMethod
    ) -> None: ...
    def set_status(self, case_id: str, status: CaseStatus) -> None: ...
    def list_recent(self, limit: int = 20) -> list[CaseRecord]: ...


class AuditRepository(Protocol):
    def append(self, event: AuditEvent) -> str: ...
    def list_for_case(self, case_id: str) -> list[AuditEvent]: ...


# Member 3 - orchestration and safety
class Orchestrator(Protocol):
    def process(self, case: CaseRecord) -> OrchestrationResult: ...
    def recompute(self, case_id: str) -> OrchestrationResult: ...


class OrchestrationResult(BaseModel):
    case_id: str
    draft: RecommendationDraft
    safety: SafetyResult
    audit_events: list[AuditEvent]
    status: CaseStatus  # must be pending_review or failed, never approved


class SafetyValidator(Protocol):
    def validate(
        self,
        draft: RecommendationDraft,
        retrieved_ids: set[str],
        tool_resource_ids: set[str],
    ) -> SafetyResult: ...
```

## 6. Orchestration Order Contract

`Orchestrator.process` MUST execute in this order and emit the named audit events:

1. `case_received` (case exists)
2. if audio: `transcribe_audio` -> `asr_completed`
3. `extract_fields` -> `fields_extracted`
4. `retrieve_protocols` -> `protocols_retrieved`
5. if `location_node_id` is not None:
   - `find_available_ambulances` -> `resources_filtered`, `route_computed`
   - `recommend_hospitals` -> `resources_filtered`
6. compose draft (template or validated optional LLM)
7. `validate_safety` -> `safety_validated`
8. persist recommendation -> `recommendation_created`
9. return `status = pending_review` (or `failed` on unrecoverable error)

A tool failure at step 5 produces a flag/audit `error` and keeps `requires_review`
true; it MUST NOT yield `approved`. (`recommend_hospitals` may emit one additional
`route_computed` per candidate or a single aggregated event; M1/M3 choose one and
document it.)

## 7. Required Audit Event Types

`case_received`, `asr_completed`, `fields_extracted`, `protocols_retrieved`,
`resources_filtered`, `route_computed`, `safety_validated`, `recommendation_created`,
`review_approved`, `review_rejected`, `error`.

Payloads contain IDs/counts/safe metadata only; no prompts, keys, raw audio, or
stack traces. `seq` strictly increases per case.

## 8. Error and Null Semantics

- Tool/service failures return typed errors (exceptions) to orchestrator, which maps
  to flags/audit and review; API maps domain errors to the error envelope.
- Missing extraction values: `None` / `"unknown"` / `[]`; `missing_fields` lists
  names among `["location", "reported_symptoms", "age_years", "consciousness",
  "breathing"]` using these exact keys.
- Required facility rule source is deterministic config/code, never LLM output.
- No component mutates another owner's contract file without review.

## 9. Change Log

| Date | Change | Requested by | Approved by |
|---|---|---|---|
| (initial) | Initial proposed agreement | Team | Pending ratification |
| 2026-12-24 | M1-02 implementation alignment: added contract validation rules, `TranscriptSegment`, resource/persistence models and enums from database/API design | Member 1 | Pending team review |
| 2026-12-24 | M1-07..M1-12 backend implementation: added `Orchestrator` protocol, actual `create_app` dependency signature, transport/response schemas, provisional audio-upload ownership (API validates/stores temp and delegates to orchestrator) and evaluation summary response; contract naming drift remains open | Member 1 | Pending team review |
