"""Shared Pydantic contracts for the multimodal emergency triage system.

Models are framework-free and preserve unknown information explicitly. They are
defined from the proposed contracts in `docs/INTERFACE_AGREEMENT.md` and the data
design in `docs/07_DATABASE_DESIGN.md`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated, Any, Literal, TypeAlias

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from triage.core.enums import (
    AmbulanceStatus,
    Breathing,
    CaseStatus,
    Consciousness,
    ExtractionMethod,
    HospitalStatus,
    InputType,
    RecommendationStatus,
    ReviewDecision,
    VehicleType,
)

Identifier: TypeAlias = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1)
]
NonEmptyStr: TypeAlias = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1)
]
NonEmptyContent: TypeAlias = Annotated[str, StringConstraints(min_length=1)]
MissingFieldName: TypeAlias = Literal[
    "location",
    "reported_symptoms",
    "age_years",
    "consciousness",
    "breathing",
]
DEFAULT_DISCLAIMER = "Academic simulation only. Not for real emergencies."


def _require_utc(value: datetime) -> datetime:
    """Require a timezone-aware UTC timestamp and normalize it to UTC."""
    if value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError("timestamp must be timezone-aware UTC")
    return value.astimezone(timezone.utc)


UtcDatetime: TypeAlias = Annotated[datetime, AfterValidator(_require_utc)]


class ContractModel(BaseModel):
    """Base model with strict unknown-field handling and finite floats."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class PatientFields(ContractModel):
    """Structured fields extracted from emergency text or a transcript."""

    location_text: NonEmptyStr | None = None
    location_node_id: Identifier | None = None
    reported_symptoms: list[NonEmptyStr] = Field(default_factory=list)
    age_years: int | None = Field(default=None, ge=0, le=120)
    consciousness: Consciousness = Consciousness.UNKNOWN
    breathing: Breathing = Breathing.UNKNOWN
    missing_fields: list[MissingFieldName] = Field(default_factory=list)
    extraction_method: ExtractionMethod = ExtractionMethod.REGEX
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)

    def compute_missing_fields(self) -> list[MissingFieldName]:
        """Derive the canonical missing-field list from current values."""
        missing: list[MissingFieldName] = []
        if self.location_text is None and self.location_node_id is None:
            missing.append("location")
        if not self.reported_symptoms:
            missing.append("reported_symptoms")
        if self.age_years is None:
            missing.append("age_years")
        if self.consciousness is Consciousness.UNKNOWN:
            missing.append("consciousness")
        if self.breathing is Breathing.UNKNOWN:
            missing.append("breathing")
        return missing

    @model_validator(mode="after")
    def _sync_missing_fields(self) -> PatientFields:
        expected = self.compute_missing_fields()
        if "missing_fields" in self.model_fields_set and set(
            self.missing_fields
        ) != set(expected):
            raise ValueError(f"missing_fields must match derived values {expected!r}")
        self.missing_fields = expected
        return self


class TranscriptSegment(ContractModel):
    """One timestamped ASR transcript segment."""

    start_sec: float = Field(ge=0.0)
    end_sec: float = Field(ge=0.0)
    text: str
    avg_logprob: float | None = None

    @model_validator(mode="after")
    def _check_segment_bounds(self) -> TranscriptSegment:
        if self.end_sec < self.start_sec:
            raise ValueError("end_sec must be greater than or equal to start_sec")
        return self


class TranscriptResult(ContractModel):
    """Result of transcribing validated audio with an injected ASR service."""

    text: str
    language: NonEmptyStr | None = None
    language_probability: float | None = Field(default=None, ge=0.0, le=1.0)
    duration_sec: float = Field(ge=0.0)
    runtime_ms: float = Field(ge=0.0)
    model_name: NonEmptyStr
    segments: list[TranscriptSegment] = Field(default_factory=list)
    status: Literal["ok", "empty", "error"]
    error: str | None = None


class CaseRecord(ContractModel):
    """Persisted emergency case lifecycle record."""

    case_id: Identifier
    input_type: InputType
    status: CaseStatus
    raw_text: str | None = None
    audio_ref: NonEmptyStr | None = None
    transcript: str | None = None
    transcript_edited: str | None = None
    patient_fields: PatientFields | None = None
    asr_metadata: dict[str, Any] | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime

    @model_validator(mode="after")
    def _check_timestamp_order(self) -> CaseRecord:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not be earlier than created_at")
        return self


class RetrievedChunk(ContractModel):
    """One protocol excerpt returned by retrieval with source metadata."""

    chunk_id: Identifier
    doc_id: Identifier
    title: NonEmptyStr
    source_name: NonEmptyStr
    section_path: NonEmptyStr | None = None
    text: NonEmptyContent
    similarity: float
    rank: int = Field(ge=1)


class RouteResult(ContractModel):
    """Deterministic route computation result from A* or Dijkstra."""

    found: bool
    path_node_ids: list[Identifier] = Field(default_factory=list)
    cost_min: float | None = Field(default=None, ge=0.0)
    distance_km: float | None = Field(default=None, ge=0.0)
    explored_nodes: int = Field(ge=0)
    runtime_ms: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _check_route_consistency(self) -> RouteResult:
        if self.found:
            if not self.path_node_ids:
                raise ValueError("found route must include path_node_ids")
            if self.cost_min is None:
                raise ValueError("found route must include cost_min")
        else:
            if self.path_node_ids:
                raise ValueError("unfound route must have empty path_node_ids")
            if self.cost_min is not None or self.distance_km is not None:
                raise ValueError(
                    "unfound route must not include cost_min or distance_km"
                )
        return self


class ExcludedResource(ContractModel):
    """Eligible-resource filter exclusion with a mandatory reason."""

    resource_id: Identifier
    reason: NonEmptyStr


class AmbulanceRecommendation(ContractModel):
    """Deterministic ambulance selection, routes and exclusions."""

    selected_ambulance_id: Identifier | None = None
    selected_route: RouteResult | None = None
    dijkstra_route: RouteResult | None = None
    candidates: list[Identifier] = Field(default_factory=list)
    excluded: list[ExcludedResource] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_selection_consistency(self) -> AmbulanceRecommendation:
        if self.selected_ambulance_id is None:
            if self.selected_route is not None:
                raise ValueError("selected_route requires selected_ambulance_id")
        elif self.selected_route is None or not self.selected_route.found:
            raise ValueError("selected ambulance must include a found route")
        return self


class HospitalCandidate(ContractModel):
    """Ranked eligible hospital candidate with deterministic route details."""

    hospital_id: Identifier
    name: NonEmptyStr
    rank: int = Field(ge=1)
    estimated_cost_min: float = Field(ge=0.0)
    route: RouteResult
    reasons: list[NonEmptyStr] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_candidate_route(self) -> HospitalCandidate:
        if not self.route.found:
            raise ValueError("ranked hospital candidate must have a found route")
        return self


class HospitalRecommendation(ContractModel):
    """Eligible hospitals ranked by deterministic rules, with exclusions."""

    required_facilities: list[NonEmptyStr] = Field(default_factory=list)
    ranked: list[HospitalCandidate] = Field(default_factory=list)
    excluded: list[ExcludedResource] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_ranking_order(self) -> HospitalRecommendation:
        ranks = [candidate.rank for candidate in self.ranked]
        if len(set(ranks)) != len(ranks):
            raise ValueError("hospital candidate ranks must be unique")
        if ranks != sorted(ranks):
            raise ValueError("hospital candidates must be ordered by rank")
        return self


class RecommendationDraft(ContractModel):
    """Draft recommendation composed from validated fields and tool results."""

    summary: NonEmptyStr
    extracted_fields: PatientFields
    sources: list[RetrievedChunk] = Field(default_factory=list)
    ambulance: AmbulanceRecommendation | None = None
    hospitals: HospitalRecommendation | None = None
    flags: list[NonEmptyStr] = Field(default_factory=list)
    requires_human_review: bool = True
    disclaimer: NonEmptyStr = DEFAULT_DISCLAIMER

    @field_validator("requires_human_review")
    @classmethod
    def _require_human_review(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("academic simulation requires human review")
        return value


class SafetyResult(ContractModel):
    """Deterministic safety validation output."""

    flags: list[NonEmptyStr] = Field(default_factory=list)
    requires_review: bool = True
    blocked: bool = False
    rule_ids: list[NonEmptyStr] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_blocked_review(self) -> SafetyResult:
        if self.blocked and not self.requires_review:
            raise ValueError("blocked safety result must require human review")
        return self


class AuditEvent(ContractModel):
    """Append-only audit event; sequence ordering is assigned by storage."""

    audit_id: Identifier | None = None
    case_id: Identifier | None = None
    seq: int | None = Field(default=None, ge=1)
    event_type: NonEmptyStr
    actor: NonEmptyStr
    payload: dict[str, Any] = Field(default_factory=dict)
    correlation_id: Identifier | None = None
    created_at: UtcDatetime | None = None


class ReviewDecisionModel(ContractModel):
    """Human reviewer decision record for a pending case."""

    review_id: Identifier | None = None
    case_id: Identifier
    decision: ReviewDecision
    reviewer: NonEmptyStr
    notes: str | None = None
    decided_at: UtcDatetime | None = None


class ExtractionResult(ContractModel):
    """Structured extraction result with optional raw output and errors."""

    fields: PatientFields
    raw_output: dict[str, Any] | None = None
    errors: list[NonEmptyStr] = Field(default_factory=list)


class OrchestrationResult(ContractModel):
    """Bounded orchestration output; never carries an approved status."""

    case_id: Identifier
    draft: RecommendationDraft
    safety: SafetyResult
    audit_events: list[AuditEvent] = Field(default_factory=list)
    status: CaseStatus

    @field_validator("status")
    @classmethod
    def _status_must_require_review(cls, value: CaseStatus) -> CaseStatus:
        allowed = {CaseStatus.PENDING_REVIEW, CaseStatus.FAILED}
        if value not in allowed:
            raise ValueError("orchestration status must be pending_review or failed")
        return value


class AmbulanceInfo(ContractModel):
    """Simulated ambulance resource record for API listings and filtering."""

    ambulance_id: Identifier
    call_sign: NonEmptyStr
    status: AmbulanceStatus
    node_id: Identifier
    vehicle_type: VehicleType
    crew_count: int = Field(ge=0)
    speed_kmph: float = Field(gt=0.0)
    equipment: list[NonEmptyStr] = Field(default_factory=list)
    fuel_pct: int = Field(ge=0, le=100)


class HospitalInfo(ContractModel):
    """Simulated hospital resource record with facility availability."""

    hospital_id: Identifier
    name: NonEmptyStr
    node_id: Identifier
    ed_active: bool
    capacity: int = Field(ge=0)
    ed_beds_free: int = Field(ge=0)
    status: HospitalStatus
    facilities: dict[str, bool] = Field(default_factory=dict)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0)
    notes: str | None = None

    @field_validator("facilities")
    @classmethod
    def _check_facility_keys(cls, value: dict[str, bool]) -> dict[str, bool]:
        if any(not name.strip() for name in value):
            raise ValueError("facility names must be non-empty")
        return value

    @model_validator(mode="after")
    def _check_bed_capacity(self) -> HospitalInfo:
        if self.ed_beds_free > self.capacity:
            raise ValueError("ed_beds_free must not exceed capacity")
        return self


class Recommendation(ContractModel):
    """Persisted recommendation summary linked to a case."""

    recommendation_id: Identifier
    case_id: Identifier
    status: RecommendationStatus
    summary: NonEmptyStr
    selected_ambulance_id: Identifier | None = None
    selected_hospital_id: Identifier | None = None
    reasons: list[NonEmptyStr] = Field(default_factory=list)
    flags: list[NonEmptyStr] = Field(default_factory=list)
    model_info: dict[str, Any] | None = None
    created_at: UtcDatetime
    updated_at: UtcDatetime

    @model_validator(mode="after")
    def _check_timestamp_order(self) -> Recommendation:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not be earlier than created_at")
        return self


__all__ = [
    "AmbulanceInfo",
    "AmbulanceRecommendation",
    "AuditEvent",
    "CaseRecord",
    "ContractModel",
    "DEFAULT_DISCLAIMER",
    "ExcludedResource",
    "ExtractionResult",
    "HospitalCandidate",
    "HospitalInfo",
    "HospitalRecommendation",
    "Identifier",
    "MissingFieldName",
    "NonEmptyContent",
    "NonEmptyStr",
    "OrchestrationResult",
    "PatientFields",
    "Recommendation",
    "RecommendationDraft",
    "RetrievedChunk",
    "ReviewDecisionModel",
    "RouteResult",
    "SafetyResult",
    "TranscriptResult",
    "TranscriptSegment",
    "UtcDatetime",
]
