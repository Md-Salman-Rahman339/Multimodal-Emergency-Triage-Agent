"""Resource listing and recommendation recompute routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from triage.api.deps import (
    get_ambulance_repository,
    get_correlation_id,
    get_emergency_service,
    get_hospital_repository,
)
from triage.api.routes.emergency import build_result_response
from triage.api.schemas import (
    AmbulanceListResponse,
    EmergencyCaseResultResponse,
    HospitalListResponse,
    RecommendationRunRequest,
)
from triage.api.services import EmergencyService
from triage.core.enums import AmbulanceStatus
from triage.storage.repository import (
    SQLiteAmbulanceRepository,
    SQLiteHospitalRepository,
)

router = APIRouter()


@router.get("/ambulances", response_model=AmbulanceListResponse)
def list_ambulances(
    ambulances: Annotated[SQLiteAmbulanceRepository, Depends(get_ambulance_repository)],
    status: Annotated[AmbulanceStatus | None, Query()] = None,
) -> AmbulanceListResponse:
    """List simulated ambulances with optional validated status filter."""
    return AmbulanceListResponse(
        ambulances=ambulances.list(status=status),
        synthetic=True,
    )


@router.get("/hospitals", response_model=HospitalListResponse)
def list_hospitals(
    hospitals: Annotated[SQLiteHospitalRepository, Depends(get_hospital_repository)],
) -> HospitalListResponse:
    """List simulated hospitals with nested facility availability."""
    return HospitalListResponse(
        hospitals=hospitals.list(),
        synthetic=True,
    )


@router.post("/recommendations", response_model=EmergencyCaseResultResponse)
def run_recommendation(
    payload: RecommendationRunRequest,
    service: Annotated[EmergencyService, Depends(get_emergency_service)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
) -> EmergencyCaseResultResponse:
    """Recompute the recommendation draft for an existing case."""
    outcome = service.recompute(payload.case_id, correlation_id)
    return build_result_response(outcome)


__all__ = ["router"]
