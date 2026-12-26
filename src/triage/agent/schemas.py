"""Allowlisted tool schemas, LLM explanation contract, and injected service protocols.

Follows ``docs/13_AI_AGENT_DESIGN.md`` and ``docs/INTERFACE_AGREEMENT.md`` without
modifying ``src/triage/core/`` or importing concrete M1/M2/M4 implementations.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, Field

from triage.core.enums import CaseStatus, ExtractionMethod
from triage.core.models import (
    AmbulanceRecommendation,
    AuditEvent,
    CaseRecord,
    ContractModel,
    ExtractionResult,
    HospitalRecommendation,
    Identifier,
    NonEmptyStr,
    PatientFields,
    Recommendation,
    RecommendationDraft,
    RetrievedChunk,
    RouteResult,
    SafetyResult,
    TranscriptResult,
)

TModel = TypeVar("TModel", bound=BaseModel)


class ToolName(str, Enum):
    """Strict allowlist of orchestration tools defined in docs/13 section 3.2."""

    TRANSCRIBE_AUDIO = "transcribe_audio"
    EXTRACT_FIELDS = "extract_fields"
    RETRIEVE_PROTOCOLS = "retrieve_protocols"
    FIND_AVAILABLE_AMBULANCES = "find_available_ambulances"
    COMPARISON_ROUTE = "comparison_route"
    RECOMMEND_HOSPITALS = "recommend_hospitals"
    VALIDATE_SAFETY = "validate_safety"
    RECORD_AUDIT = "record_audit"


class TranscribeAudioArgs(ContractModel):
    """Arguments for the ``transcribe_audio`` tool."""

    audio_ref: NonEmptyStr
    language: NonEmptyStr | None = "bn"


class ExtractFieldsArgs(ContractModel):
    """Arguments for the ``extract_fields`` tool."""

    text: NonEmptyStr


class RetrieveProtocolsArgs(ContractModel):
    """Arguments for the ``retrieve_protocols`` tool."""

    query: NonEmptyStr
    top_k: int = Field(default=4, ge=1, le=10)


class RetrieveProtocolsOutput(ContractModel):
    """Validated output wrapper for protocol retrieval."""

    chunks: list[RetrievedChunk] = Field(default_factory=list)


class FindAmbulancesArgs(ContractModel):
    """Arguments for the ``find_available_ambulances`` tool."""

    origin_node_id: Identifier


class ComparisonRouteArgs(ContractModel):
    """Arguments for the ``comparison_route`` tool."""

    origin_node_id: Identifier
    destination_node_id: Identifier


class ComparisonRouteOutput(ContractModel):
    """A* vs Dijkstra baseline route comparison result."""

    astar: RouteResult
    dijkstra: RouteResult


class RecommendHospitalsArgs(ContractModel):
    """Arguments for the ``recommend_hospitals`` tool."""

    origin_node_id: Identifier
    required_facilities: list[NonEmptyStr] = Field(default_factory=list)


class ValidateSafetyArgs(ContractModel):
    """Arguments for the ``validate_safety`` tool."""

    draft: RecommendationDraft
    retrieved_ids: list[Identifier] = Field(default_factory=list)
    tool_resource_ids: list[Identifier] = Field(default_factory=list)
    source_text: str | None = None
    asr_status: str | None = None
    asr_duration_sec: float | None = None
    asr_confidence: float | None = None
    tool_ambulance: AmbulanceRecommendation | None = None
    tool_hospitals: HospitalRecommendation | None = None
    retrieved_chunks: list[RetrievedChunk] | None = None
    secondary_fields: PatientFields | None = None
    valid_graph_node_ids: list[Identifier] | None = None


class RecordAuditArgs(ContractModel):
    """Arguments for the ``record_audit`` tool."""

    event: AuditEvent


class RecordAuditOutput(ContractModel):
    """Validated output wrapper for ``record_audit``."""

    audit_id: NonEmptyStr


class ToolCall(ContractModel):
    """Structured tool invocation request passed into ``ToolRegistry``."""

    tool_name: NonEmptyStr
    args: dict[str, Any] = Field(default_factory=dict)
    case_id: Identifier | None = None
    correlation_id: Identifier | None = None


class ToolResult(ContractModel):
    """Typed outcome returned by ``ToolRegistry.run`` without leaking exceptions."""

    tool_name: NonEmptyStr
    ok: bool
    output: Any = None
    error_code: NonEmptyStr | None = None
    error_message: NonEmptyStr | None = None
    runtime_ms: float = Field(default=0.0, ge=0.0)


class LLMExplanation(ContractModel):
    """Strict schema returned by optional LLM explanation composition."""

    explanation: NonEmptyStr
    citations: list[Identifier] = Field(default_factory=list)


class ASRAdapterProtocol(Protocol):
    """Injected M2 speech-to-text adapter interface."""

    def transcribe(
        self, audio_ref: str, *, language: str | None = "bn"
    ) -> TranscriptResult: ...


class ExtractorProtocol(Protocol):
    """Injected M2 structured patient-field extractor interface."""

    def extract(self, text: str) -> ExtractionResult | PatientFields: ...


class LLMClientProtocol(Protocol):
    """Injected M2 provider-neutral JSON-completion LLM client interface."""

    def complete_json(
        self, *, system: str, user: str, schema: type[TModel]
    ) -> TModel: ...


class AmbulanceServiceProtocol(Protocol):
    """Injected M4 deterministic ambulance recommendation interface."""

    def recommend(self, origin_node_id: str) -> AmbulanceRecommendation: ...


class HospitalServiceProtocol(Protocol):
    """Injected M4 deterministic hospital filtering/ranking interface."""

    def recommend(
        self, origin_node_id: str, required_facilities: frozenset[str]
    ) -> HospitalRecommendation: ...


class RouteComparatorProtocol(Protocol):
    """Injected M4 A*-vs-Dijkstra comparison interface."""

    def compare(
        self, origin_node_id: str, destination_node_id: str
    ) -> ComparisonRouteOutput: ...


class SafetyValidatorProtocol(Protocol):
    """Injected M3 deterministic safety validation interface."""

    def validate(
        self,
        draft: RecommendationDraft,
        retrieved_ids: set[str],
        tool_resource_ids: set[str],
    ) -> SafetyResult: ...


class CaseStoreProtocol(Protocol):
    """Structural protocol matching M1's CaseRepository for DI and offline fakes."""

    def get(self, case_id: str) -> CaseRecord | None: ...

    def save_fields(
        self,
        case_id: str,
        fields: PatientFields,
        method: ExtractionMethod | None = None,
    ) -> None: ...

    def save_transcript(
        self,
        case_id: str,
        transcript: str,
        asr_metadata: dict[str, Any] | None = None,
    ) -> None: ...

    def set_status(self, case_id: str, status: CaseStatus) -> None: ...


class AuditStoreProtocol(Protocol):
    """Structural protocol matching M1's AuditRepository for DI and offline fakes."""

    def append(self, event: AuditEvent) -> str: ...

    def list_for_case(self, case_id: str) -> list[AuditEvent]: ...


class RecommendationStoreProtocol(Protocol):
    """Structural protocol matching M1's RecommendationRepository."""

    def save(self, recommendation: Recommendation) -> Any: ...


__all__ = [
    "ASRAdapterProtocol",
    "AmbulanceServiceProtocol",
    "AuditStoreProtocol",
    "CaseStoreProtocol",
    "ComparisonRouteArgs",
    "ComparisonRouteOutput",
    "ExtractFieldsArgs",
    "ExtractorProtocol",
    "FindAmbulancesArgs",
    "HospitalServiceProtocol",
    "LLMClientProtocol",
    "LLMExplanation",
    "RecommendHospitalsArgs",
    "RecommendationStoreProtocol",
    "RecordAuditArgs",
    "RecordAuditOutput",
    "RetrieveProtocolsArgs",
    "RetrieveProtocolsOutput",
    "RouteComparatorProtocol",
    "SafetyValidatorProtocol",
    "ToolCall",
    "ToolName",
    "ToolResult",
    "TranscribeAudioArgs",
    "ValidateSafetyArgs",
]
