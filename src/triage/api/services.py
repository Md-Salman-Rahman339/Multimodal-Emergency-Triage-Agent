"""Application service layer used by emergency, field and recommendation routes."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import ValidationError as PydanticValidationError

from triage.config.settings import Settings
from triage.core.enums import Algorithm, CaseStatus, ExtractionMethod, InputType
from triage.core.exceptions import (
    ConflictError,
    InternalError,
    NotFoundError,
    PayloadTooLargeError,
    TriageError,
    TriageValidationError,
    UnsupportedMediaTypeError,
)
from triage.core.models import (
    AuditEvent,
    CaseRecord,
    OrchestrationResult,
    PatientFields,
    Recommendation,
    ReviewDecisionModel,
)
from triage.core.protocols import Orchestrator
from triage.storage.audit import SQLiteAuditRepository
from triage.storage.db import utc_now
from triage.storage.repository import (
    RecommendationHospitalRecord,
    RecommendationSourceRecord,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteProtocolRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
    StoredRoute,
)

logger = logging.getLogger("triage.api.services")

ALLOWED_AUDIO_CONTENT_TYPES = frozenset(
    {
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/mpeg",
        "audio/mp3",
        "audio/mp4",
        "audio/x-m4a",
        "audio/m4a",
        "audio/ogg",
        "application/ogg",
    }
)
ALLOWED_AUDIO_SUFFIXES = frozenset({".wav", ".mp3", ".m4a", ".ogg"})
_TERMINAL_STATUSES = frozenset(
    {CaseStatus.APPROVED, CaseStatus.REJECTED, CaseStatus.FAILED}
)


@dataclass(frozen=True)
class ProcessingOutcome:
    """Stored case, orchestration result and persisted audit events."""

    case: CaseRecord
    result: OrchestrationResult
    audit_events: list[AuditEvent]


@dataclass(frozen=True)
class CaseDetailData:
    """Aggregated storage data for a case detail response."""

    case: CaseRecord
    recommendation: Recommendation | None
    sources: list[RecommendationSourceRecord]
    hospital_entries: list[RecommendationHospitalRecord]
    routes: list[StoredRoute]
    review: ReviewDecisionModel | None
    audit_events: list[AuditEvent]


def _actor(operator_id: str | None) -> str:
    return f"operator:{operator_id}" if operator_id else "operator"


class EmergencyService:
    """Thin application orchestration around repositories and the orchestrator."""

    def __init__(
        self,
        *,
        settings: Settings,
        orchestrator: Orchestrator,
        cases: SQLiteCaseRepository,
        audit: SQLiteAuditRepository,
        recommendations: SQLiteRecommendationRepository,
        routes: SQLiteRouteRepository,
        reviews: SQLiteReviewRepository,
        protocols: SQLiteProtocolRepository,
        hospitals: SQLiteHospitalRepository,
        audio_temp_dir: Path,
    ) -> None:
        self._settings = settings
        self._orchestrator = orchestrator
        self._cases = cases
        self._audit = audit
        self._recommendations = recommendations
        self._routes = routes
        self._reviews = reviews
        self._protocols = protocols
        self._hospitals = hospitals
        self._audio_temp_dir = audio_temp_dir

    def submit_text(
        self, text: str, operator_id: str | None, correlation_id: str
    ) -> ProcessingOutcome:
        """Create a text case and run the injected orchestrator."""
        del operator_id
        now = utc_now()
        case = CaseRecord(
            case_id=str(uuid4()),
            input_type=InputType.TEXT,
            status=CaseStatus.RECEIVED,
            raw_text=text,
            created_at=now,
            updated_at=now,
        )
        self._cases.create(case)
        return self._process_new_case(case, correlation_id)

    def submit_audio(
        self,
        *,
        data: bytes,
        filename: str | None,
        content_type: str | None,
        operator_id: str | None,
        correlation_id: str,
    ) -> ProcessingOutcome:
        """Validate and temporarily store audio, then run the pipeline."""
        del operator_id
        if not data:
            raise TriageValidationError("Audio file must not be empty")
        max_bytes = self._settings.max_upload_mb * 1024 * 1024
        if len(data) > max_bytes:
            raise PayloadTooLargeError(
                f"Audio upload exceeds {self._settings.max_upload_mb} MB limit"
            )
        normalized_type = (content_type or "").split(";", 1)[0].strip().lower()
        suffix = Path(filename or "").suffix.lower()
        if (
            normalized_type not in ALLOWED_AUDIO_CONTENT_TYPES
            or suffix not in ALLOWED_AUDIO_SUFFIXES
        ):
            raise UnsupportedMediaTypeError(
                "Only WAV, MP3, M4A or OGG audio uploads are supported"
            )
        self._audio_temp_dir.mkdir(parents=True, exist_ok=True)
        now = utc_now()
        case_id = str(uuid4())
        audio_path = self._audio_temp_dir / f"{case_id}{suffix}"
        audio_path.write_bytes(data)
        try:
            case = CaseRecord(
                case_id=case_id,
                input_type=InputType.AUDIO,
                status=CaseStatus.RECEIVED,
                audio_ref=str(audio_path),
                created_at=now,
                updated_at=now,
            )
            self._cases.create(case)
            return self._process_new_case(case, correlation_id)
        finally:
            audio_path.unlink(missing_ok=True)

    def _process_new_case(
        self, case: CaseRecord, correlation_id: str
    ) -> ProcessingOutcome:
        try:
            result = self._orchestrator.process(case)
        except Exception as exc:
            self._record_failure(
                case.case_id,
                stage="orchestrator",
                exc=exc,
                correlation_id=correlation_id,
                mark_failed=True,
            )
            raise
        return self._collect_outcome(case.case_id, result)

    def _collect_outcome(
        self, case_id: str, result: OrchestrationResult
    ) -> ProcessingOutcome:
        stored = self._cases.get(case_id)
        if stored is None:
            raise InternalError("Case disappeared after pipeline execution")
        self._persist_recommendation_artifacts(stored, result)
        return ProcessingOutcome(
            case=stored,
            result=result,
            audit_events=self._audit.list_for_case(case_id),
        )

    def _persist_recommendation_artifacts(
        self,
        case: CaseRecord,
        result: OrchestrationResult,
    ) -> None:
        """Persist stored citations, hospital rankings and route rows."""
        recommendation = self._recommendations.get_latest_for_case(case.case_id)
        if recommendation is None:
            return
        draft = result.draft

        if draft.sources:
            stored_sources: list[RecommendationSourceRecord] = []
            for chunk in draft.sources:
                if self._protocols.get_chunk(chunk.chunk_id) is None:
                    continue
                stored_sources.append(
                    RecommendationSourceRecord(
                        recommendation_id=recommendation.recommendation_id,
                        chunk_id=chunk.chunk_id,
                        similarity_score=chunk.similarity,
                        rank=chunk.rank,
                        cited_text=chunk.text,
                    )
                )
            if stored_sources:
                self._recommendations.save_sources(stored_sources)
        if draft.hospitals is not None:
            hospital_entries: list[RecommendationHospitalRecord] = []
            max_rank = 0
            for candidate in draft.hospitals.ranked:
                if self._hospitals.get(candidate.hospital_id) is None:
                    continue
                max_rank = max(max_rank, candidate.rank)
                hospital_entries.append(
                    RecommendationHospitalRecord(
                        recommendation_id=recommendation.recommendation_id,
                        hospital_id=candidate.hospital_id,
                        rank=candidate.rank,
                        estimated_cost_min=candidate.estimated_cost_min,
                        eligible=True,
                        reason=(
                            "; ".join(candidate.reasons) if candidate.reasons else None
                        ),
                    )
                )
            for offset, excluded in enumerate(
                draft.hospitals.excluded,
                start=max_rank + 1,
            ):
                if self._hospitals.get(excluded.resource_id) is None:
                    continue
                hospital_entries.append(
                    RecommendationHospitalRecord(
                        recommendation_id=recommendation.recommendation_id,
                        hospital_id=excluded.resource_id,
                        rank=offset,
                        estimated_cost_min=None,
                        eligible=False,
                        reason=excluded.reason,
                    )
                )
            self._recommendations.save_hospitals(hospital_entries)
        ambulance = draft.ambulance
        if ambulance is not None and ambulance.selected_ambulance_id is not None:
            case_origin = (
                case.patient_fields.location_node_id
                if case.patient_fields is not None
                else None
            )
            for algorithm, route in (
                (Algorithm.ASTAR, ambulance.selected_route),
                (Algorithm.DIJKSTRA, ambulance.dijkstra_route),
            ):
                if route is None:
                    continue
                if route.path_node_ids:
                    origin_node = route.path_node_ids[0]
                    destination_node = route.path_node_ids[-1]
                elif case_origin is not None:
                    origin_node = case_origin
                    destination_node = case_origin
                else:
                    continue
                self._routes.save(
                    case_id=case.case_id,
                    algorithm=algorithm,
                    origin_node_id=origin_node,
                    destination_node_id=destination_node,
                    result=route,
                    ambulance_id=ambulance.selected_ambulance_id,
                )

    def _record_failure(
        self,
        case_id: str,
        *,
        stage: str,
        exc: Exception,
        correlation_id: str,
        mark_failed: bool,
    ) -> None:
        if mark_failed:
            try:
                current = self._cases.get(case_id)
                if current is not None and current.status in {
                    CaseStatus.RECEIVED,
                    CaseStatus.PROCESSING,
                }:
                    self._cases.set_status(case_id, CaseStatus.FAILED)
            except (ConflictError, NotFoundError):
                pass
        error_code = exc.code if isinstance(exc, TriageError) else "internal_error"
        try:
            self._audit.append(
                AuditEvent(
                    case_id=case_id,
                    event_type="error",
                    actor="system",
                    payload={"stage": stage, "error_code": error_code},
                    correlation_id=correlation_id or None,
                )
            )
        except Exception:
            logger.exception(
                "Failed to record pipeline error audit (correlation_id=%s)",
                correlation_id,
            )

    def _recompute_after_edit(
        self, case_id: str, correlation_id: str
    ) -> ProcessingOutcome:
        try:
            result = self._orchestrator.recompute(case_id)
        except Exception as exc:
            self._record_failure(
                case_id,
                stage="recompute",
                exc=exc,
                correlation_id=correlation_id,
                mark_failed=False,
            )
            raise
        return self._collect_outcome(case_id, result)

    def update_transcript(
        self,
        case_id: str,
        transcript_edited: str,
        operator_id: str | None,
        correlation_id: str,
    ) -> ProcessingOutcome:
        """Persist an operator transcript edit, audit it and re-extract."""
        existing = self._cases.get(case_id)
        if existing is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        self._cases.update_transcript(case_id, transcript_edited)
        self._audit.append(
            AuditEvent(
                case_id=case_id,
                event_type="transcript_edited",
                actor=_actor(operator_id),
                payload={"transcript_length": len(transcript_edited)},
                correlation_id=correlation_id or None,
            )
        )
        return self._recompute_after_edit(case_id, correlation_id)

    def update_fields(
        self,
        case_id: str,
        updates: dict[str, Any],
        operator_id: str | None,
        correlation_id: str,
    ) -> ProcessingOutcome:
        """Merge operator field corrections, audit them and re-extract."""
        existing = self._cases.get(case_id)
        if existing is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        current = existing.patient_fields or PatientFields()
        merged_data = current.model_dump()
        for key, value in updates.items():
            if key in {
                "location_text",
                "location_node_id",
                "age_years",
                "confidence",
            }:
                merged_data[key] = value
            elif key in {"reported_symptoms", "consciousness", "breathing"}:
                if value is None:
                    raise TriageValidationError(
                        f"{key} cannot be null; omit it to keep the existing value"
                    )
                merged_data[key] = value
            else:
                raise TriageValidationError(f"Unknown field update: {key}")
        merged_data["extraction_method"] = ExtractionMethod.OPERATOR.value
        merged_data.pop("missing_fields", None)
        try:
            updated_fields = PatientFields.model_validate(merged_data)
        except PydanticValidationError as exc:
            raise TriageValidationError("Invalid patient field update") from exc
        self._cases.save_fields(case_id, updated_fields, ExtractionMethod.OPERATOR)
        self._audit.append(
            AuditEvent(
                case_id=case_id,
                event_type="fields_updated",
                actor=_actor(operator_id),
                payload={
                    "missing_fields": list(updated_fields.missing_fields),
                    "extraction_method": updated_fields.extraction_method.value,
                },
                correlation_id=correlation_id or None,
            )
        )
        return self._recompute_after_edit(case_id, correlation_id)

    def recompute(self, case_id: str, correlation_id: str) -> ProcessingOutcome:
        """Re-run recommendation for an existing pending-review case."""
        existing = self._cases.get(case_id)
        if existing is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        if existing.status in _TERMINAL_STATUSES:
            raise ConflictError(
                f"Case '{case_id}' is {existing.status.value} and cannot be recomputed"
            )
        if existing.patient_fields is None:
            raise TriageValidationError(
                "Case has no extracted patient fields to recompute"
            )
        if existing.status is not CaseStatus.PENDING_REVIEW:
            raise ConflictError(
                f"Case '{case_id}' must be pending_review before recomputation"
            )
        return self._recompute_after_edit(case_id, correlation_id)

    def get_case_detail(self, case_id: str) -> CaseDetailData:
        """Load all stored context for a case detail view."""
        case = self._cases.get(case_id)
        if case is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        recommendation = self._recommendations.get_latest_for_case(case_id)
        sources = (
            self._recommendations.list_sources(recommendation.recommendation_id)
            if recommendation is not None
            else []
        )
        hospital_entries = (
            self._recommendations.list_hospitals(recommendation.recommendation_id)
            if recommendation is not None
            else []
        )
        return CaseDetailData(
            case=case,
            recommendation=recommendation,
            sources=sources,
            hospital_entries=hospital_entries,
            routes=self._routes.list_for_case(case_id),
            review=self._reviews.get_for_case(case_id),
            audit_events=self._audit.list_for_case(case_id),
        )


__all__ = [
    "ALLOWED_AUDIO_CONTENT_TYPES",
    "ALLOWED_AUDIO_SUFFIXES",
    "CaseDetailData",
    "EmergencyService",
    "ProcessingOutcome",
]
