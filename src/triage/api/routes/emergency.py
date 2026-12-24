"""Emergency intake, case retrieval, transcript and field correction routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, UploadFile

from triage.api.deps import (
    get_correlation_id,
    get_emergency_service,
    get_settings,
)
from triage.api.schemas import (
    CaseDetailResponse,
    EmergencyCaseResultResponse,
    EmergencyTextRequest,
    FieldUpdateRequest,
    HospitalRankingView,
    RouteView,
    SourceReferenceView,
    TranscriptUpdateRequest,
)
from triage.api.services import (
    CaseDetailData,
    EmergencyService,
    ProcessingOutcome,
)
from triage.config.settings import Settings
from triage.core.enums import CaseStatus
from triage.core.models import DEFAULT_DISCLAIMER

router = APIRouter()


def build_result_response(
    outcome: ProcessingOutcome,
) -> EmergencyCaseResultResponse:
    """Map a service outcome to the transport response model."""
    case = outcome.case
    draft = outcome.result.draft
    fields = case.patient_fields or draft.extracted_fields
    flags = list(dict.fromkeys([*draft.flags, *outcome.result.safety.flags]))
    requires_review = (
        case.status is CaseStatus.PENDING_REVIEW and draft.requires_human_review
    )
    return EmergencyCaseResultResponse(
        case_id=case.case_id,
        status=case.status,
        input_type=case.input_type,
        transcript=case.transcript,
        transcript_edited=case.transcript_edited,
        asr_metadata=case.asr_metadata,
        patient_fields=fields,
        missing_fields=[str(item) for item in fields.missing_fields],
        retrieved_sources=draft.sources,
        ambulance_recommendation=draft.ambulance,
        hospital_recommendation=draft.hospitals,
        flags=flags,
        requires_human_review=requires_review,
        disclaimer=draft.disclaimer,
        audit_events=outcome.audit_events,
    )


def build_case_detail_response(data: CaseDetailData) -> CaseDetailResponse:
    """Map aggregated repository data to the case detail response."""
    recommendation = data.recommendation
    missing_fields = (
        [str(item) for item in data.case.patient_fields.missing_fields]
        if data.case.patient_fields is not None
        else []
    )
    return CaseDetailResponse(
        case=data.case,
        recommendation=recommendation,
        sources=[
            SourceReferenceView(
                chunk_id=source.chunk_id,
                similarity_score=source.similarity_score,
                rank=source.rank,
                cited_text=source.cited_text,
            )
            for source in data.sources
        ],
        hospital_entries=[
            HospitalRankingView(
                hospital_id=entry.hospital_id,
                rank=entry.rank,
                estimated_cost_min=entry.estimated_cost_min,
                eligible=entry.eligible,
                reason=entry.reason,
            )
            for entry in data.hospital_entries
        ],
        routes=[
            RouteView(
                route_id=route.route_id,
                case_id=route.case_id,
                algorithm=route.algorithm,
                origin_node_id=route.origin_node_id,
                destination_node_id=route.destination_node_id,
                result=route.result,
                ambulance_id=route.ambulance_id,
            )
            for route in data.routes
        ],
        review=data.review,
        audit_events=data.audit_events,
        flags=list(recommendation.flags) if recommendation is not None else [],
        missing_fields=missing_fields,
        requires_human_review=data.case.status
        in {
            CaseStatus.RECEIVED,
            CaseStatus.PROCESSING,
            CaseStatus.PENDING_REVIEW,
        },
        disclaimer=DEFAULT_DISCLAIMER,
    )


@router.post(
    "/emergency/text",
    response_model=EmergencyCaseResultResponse,
    status_code=201,
)
def submit_emergency_text(
    payload: EmergencyTextRequest,
    service: Annotated[EmergencyService, Depends(get_emergency_service)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
) -> EmergencyCaseResultResponse:
    """Create a case from emergency text and run the pipeline."""
    outcome = service.submit_text(payload.text, payload.operator_id, correlation_id)
    return build_result_response(outcome)


@router.post(
    "/emergency/audio",
    response_model=EmergencyCaseResultResponse,
    status_code=201,
)
async def submit_emergency_audio(
    file: Annotated[UploadFile, File()],
    settings: Annotated[Settings, Depends(get_settings)],
    service: Annotated[EmergencyService, Depends(get_emergency_service)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
    operator_id: Annotated[str | None, Form()] = None,
    language: Annotated[str | None, Form()] = "bn",
) -> EmergencyCaseResultResponse:
    """Validate an audio upload, store it temporarily and run the pipeline."""
    del language
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 2)
    outcome = service.submit_audio(
        data=data,
        filename=file.filename,
        content_type=file.content_type,
        operator_id=operator_id,
        correlation_id=correlation_id,
    )
    return build_result_response(outcome)


@router.get(
    "/emergency/{case_id}",
    response_model=CaseDetailResponse,
)
def get_emergency_case(
    case_id: str,
    service: Annotated[EmergencyService, Depends(get_emergency_service)],
) -> CaseDetailResponse:
    """Return full stored state for one case."""
    return build_case_detail_response(service.get_case_detail(case_id))


@router.post(
    "/emergency/{case_id}/transcript",
    response_model=EmergencyCaseResultResponse,
)
def update_emergency_transcript(
    case_id: str,
    payload: TranscriptUpdateRequest,
    service: Annotated[EmergencyService, Depends(get_emergency_service)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
) -> EmergencyCaseResultResponse:
    """Persist an operator transcript correction and re-run extraction."""
    outcome = service.update_transcript(
        case_id,
        payload.transcript_edited,
        payload.operator_id,
        correlation_id,
    )
    return build_result_response(outcome)


@router.put(
    "/emergency/{case_id}/fields",
    response_model=EmergencyCaseResultResponse,
)
def update_emergency_fields(
    case_id: str,
    payload: FieldUpdateRequest,
    service: Annotated[EmergencyService, Depends(get_emergency_service)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
) -> EmergencyCaseResultResponse:
    """Persist operator field corrections and re-run recommendation."""
    updates = payload.model_dump(exclude_unset=True, exclude={"operator_id"})
    outcome = service.update_fields(
        case_id, updates, payload.operator_id, correlation_id
    )
    return build_result_response(outcome)


__all__ = [
    "build_case_detail_response",
    "build_result_response",
    "router",
]
