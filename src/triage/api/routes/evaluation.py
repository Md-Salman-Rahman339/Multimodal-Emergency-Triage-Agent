"""Evaluation summary route."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import ValidationError as PydanticValidationError

from triage.api.deps import (
    EvaluationSummaryProvider,
    get_evaluation_provider,
)
from triage.api.schemas import EvaluationSummaryResponse
from triage.core.exceptions import ServiceUnavailableError

router = APIRouter()


@router.get(
    "/evaluation/summary",
    response_model=EvaluationSummaryResponse,
)
def get_evaluation_summary(
    provider: Annotated[EvaluationSummaryProvider, Depends(get_evaluation_provider)],
) -> EvaluationSummaryResponse:
    """Return measured evaluation artifacts or an explicit empty state."""
    summary = provider.get_summary()
    try:
        return EvaluationSummaryResponse.model_validate(summary)
    except PydanticValidationError as exc:
        raise ServiceUnavailableError("Evaluation summary is unavailable") from exc


__all__ = ["router"]
