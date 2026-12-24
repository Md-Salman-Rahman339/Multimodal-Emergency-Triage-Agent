"""Human review approve/reject routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from triage.api.deps import get_correlation_id, get_review_repository
from triage.api.schemas import ReviewActionRequest, ReviewResponse
from triage.core.enums import CaseStatus, ReviewDecision
from triage.core.models import ReviewDecisionModel
from triage.storage.repository import SQLiteReviewRepository

router = APIRouter()


def _review_response(case_id: str, review: ReviewDecisionModel) -> ReviewResponse:
    status = (
        CaseStatus.APPROVED
        if review.decision is ReviewDecision.APPROVED
        else CaseStatus.REJECTED
    )
    return ReviewResponse(case_id=case_id, status=status, review=review)


@router.post(
    "/reviews/{case_id}/approve",
    response_model=ReviewResponse,
)
def approve_case(
    case_id: str,
    payload: ReviewActionRequest,
    reviews: Annotated[SQLiteReviewRepository, Depends(get_review_repository)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
) -> ReviewResponse:
    """Approve a pending-review case and record the operator decision."""
    review = reviews.record_decision(
        case_id,
        ReviewDecision.APPROVED,
        payload.reviewer,
        payload.notes,
        correlation_id=correlation_id or None,
    )
    return _review_response(case_id, review)


@router.post(
    "/reviews/{case_id}/reject",
    response_model=ReviewResponse,
)
def reject_case(
    case_id: str,
    payload: ReviewActionRequest,
    reviews: Annotated[SQLiteReviewRepository, Depends(get_review_repository)],
    correlation_id: Annotated[str, Depends(get_correlation_id)],
) -> ReviewResponse:
    """Reject a pending-review case and record the operator decision."""
    review = reviews.record_decision(
        case_id,
        ReviewDecision.REJECTED,
        payload.reviewer,
        payload.notes,
        correlation_id=correlation_id or None,
    )
    return _review_response(case_id, review)


__all__ = ["router"]
