"""HTTP request/response schemas for the FastAPI transport layer."""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from triage.core.enums import (
    Algorithm,
    Breathing,
    CaseStatus,
    Consciousness,
    InputType,
)
from triage.core.models import (
    DEFAULT_DISCLAIMER,
    AmbulanceInfo,
    AmbulanceRecommendation,
    AuditEvent,
    CaseRecord,
    HospitalInfo,
    HospitalRecommendation,
    PatientFields,
    Recommendation,
    RetrievedChunk,
    ReviewDecisionModel,
    RouteResult,
)

Text2000 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]
Transcript5000 = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
LocationText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
]


def _reject_control_characters(value: str) -> str:
    for character in value:
        if (ord(character) < 32 and character not in {"\n", "\r", "\t"}) or (
            ord(character) == 127
        ):
            raise ValueError("must not contain control characters")
    return value


class APIModel(BaseModel):
    """Base request/response model rejecting unexpected fields."""

    model_config = ConfigDict(extra="forbid")


class EmergencyTextRequest(APIModel):
    """Request body for emergency text submission."""

    text: Text2000
    operator_id: ShortText | None = None

    @field_validator("text")
    @classmethod
    def _validate_text_characters(cls, value: str) -> str:
        return _reject_control_characters(value)

    @field_validator("operator_id", mode="before")
    @classmethod
    def _empty_operator_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class TranscriptUpdateRequest(APIModel):
    """Request body for an operator transcript correction."""

    transcript_edited: Transcript5000
    operator_id: ShortText | None = None

    @field_validator("transcript_edited")
    @classmethod
    def _validate_transcript_characters(cls, value: str) -> str:
        return _reject_control_characters(value)

    @field_validator("operator_id", mode="before")
    @classmethod
    def _empty_operator_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class FieldUpdateRequest(APIModel):
    """Partial operator correction of structured patient fields."""

    location_text: LocationText | None = None
    location_node_id: ShortText | None = None
    reported_symptoms: (
        list[
            Annotated[
                str,
                StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
            ]
        ]
        | None
    ) = None
    age_years: int | None = Field(default=None, ge=0, le=120)
    consciousness: Consciousness | None = None
    breathing: Breathing | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    operator_id: ShortText | None = None

    @field_validator("operator_id", mode="before")
    @classmethod
    def _empty_operator_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _validate_update(self) -> FieldUpdateRequest:
        provided = self.model_fields_set - {"operator_id"}
        if not provided:
            raise ValueError("at least one field must be supplied")
        for field_name in ("reported_symptoms", "consciousness", "breathing"):
            if (
                field_name in self.model_fields_set
                and getattr(self, field_name) is None
            ):
                raise ValueError(
                    f"{field_name} cannot be null; omit it to keep the existing value"
                )
        return self


class ReviewActionRequest(APIModel):
    """Request body for approve or reject action."""

    reviewer: ShortText
    notes: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None
    ) = None

    @field_validator("notes", mode="before")
    @classmethod
    def _empty_notes_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value


class RecommendationRunRequest(APIModel):
    """Request body for recomputing recommendation for an existing case."""

    case_id: ShortText


class EmergencyCaseResultResponse(APIModel):
    """Response for text/audio submission, edits and recommendation recompute."""

    case_id: str
    status: CaseStatus
    input_type: InputType
    transcript: str | None = None
    transcript_edited: str | None = None
    asr_metadata: dict[str, Any] | None = None
    patient_fields: PatientFields | None = None
    missing_fields: list[str] = Field(default_factory=list)
    retrieved_sources: list[RetrievedChunk] = Field(default_factory=list)
    ambulance_recommendation: AmbulanceRecommendation | None = None
    hospital_recommendation: HospitalRecommendation | None = None
    flags: list[str] = Field(default_factory=list)
    requires_human_review: bool = True
    disclaimer: str = DEFAULT_DISCLAIMER
    audit_events: list[AuditEvent] = Field(default_factory=list)


class SourceReferenceView(APIModel):
    """Stored citation reference for a recommendation."""

    chunk_id: str
    similarity_score: float
    rank: int
    cited_text: str | None = None


class HospitalRankingView(APIModel):
    """Stored hospital ranking/exclusion entry."""

    hospital_id: str
    rank: int
    estimated_cost_min: float | None = None
    eligible: bool
    reason: str | None = None


class RouteView(APIModel):
    """Stored route result with computation metadata."""

    route_id: str
    case_id: str
    algorithm: Algorithm
    origin_node_id: str
    destination_node_id: str
    result: RouteResult
    ambulance_id: str | None = None


class CaseDetailResponse(APIModel):
    """Full case state for the dashboard detail view."""

    case: CaseRecord
    recommendation: Recommendation | None = None
    sources: list[SourceReferenceView] = Field(default_factory=list)
    hospital_entries: list[HospitalRankingView] = Field(default_factory=list)
    routes: list[RouteView] = Field(default_factory=list)
    review: ReviewDecisionModel | None = None
    audit_events: list[AuditEvent] = Field(default_factory=list)
    flags: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    requires_human_review: bool = True
    disclaimer: str = DEFAULT_DISCLAIMER


class ReviewResponse(APIModel):
    """Response for approve/reject review actions."""

    case_id: str
    status: CaseStatus
    review: ReviewDecisionModel


class AuditLogListResponse(APIModel):
    """Response for audit log queries."""

    events: list[AuditEvent]


class AmbulanceListResponse(APIModel):
    """Response for simulated ambulance listing."""

    ambulances: list[AmbulanceInfo]
    synthetic: bool = True


class HospitalListResponse(APIModel):
    """Response for simulated hospital listing."""

    hospitals: list[HospitalInfo]
    synthetic: bool = True


class EvaluationSummaryResponse(APIModel):
    """Measured evaluation summary or explicit not-measured empty state.

    Unknown measured artifact fields are allowed so a real evaluation artifact
    can be exposed without inventing a schema before M4 fixes its format.
    """

    model_config = ConfigDict(extra="allow")

    status: str
    metrics: dict[str, Any] | None = None
    message: str | None = None


class HealthResponse(APIModel):
    """Health check response with non-sensitive status only."""

    status: str
    db: str
    index_loaded: bool


__all__ = [
    "AmbulanceListResponse",
    "AuditLogListResponse",
    "CaseDetailResponse",
    "EmergencyCaseResultResponse",
    "EmergencyTextRequest",
    "EvaluationSummaryResponse",
    "FieldUpdateRequest",
    "HealthResponse",
    "HospitalListResponse",
    "HospitalRankingView",
    "RecommendationRunRequest",
    "ReviewActionRequest",
    "ReviewResponse",
    "RouteView",
    "SourceReferenceView",
    "TranscriptUpdateRequest",
]
