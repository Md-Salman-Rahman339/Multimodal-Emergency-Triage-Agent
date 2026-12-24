"""FastAPI dependency providers backed by the application state."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol, cast

from fastapi import Request

from triage.api.services import EmergencyService
from triage.config.settings import Settings
from triage.core.exceptions import ServiceUnavailableError
from triage.core.protocols import Orchestrator
from triage.storage.audit import SQLiteAuditRepository
from triage.storage.repository import (
    SQLiteAmbulanceRepository,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
)

_SENSITIVE_ARTIFACT_KEYS = frozenset(
    {"path", "file", "file_path", "artifact_path", "raw_path", "directory"}
)


class EvaluationSummaryProvider(Protocol):
    """Provider for measured evaluation summary artifacts."""

    def get_summary(self) -> dict[str, Any]:
        """Return a measured artifact, or an explicit not-measured state."""
        ...


def _empty_evaluation_summary() -> dict[str, Any]:
    return {
        "status": "not_measured",
        "metrics": None,
        "message": "No evaluation run has been recorded.",
    }


def _strip_sensitive_keys(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): _strip_sensitive_keys(item)
            for key, item in value.items()
            if str(key).lower() not in _SENSITIVE_ARTIFACT_KEYS
        }
    if isinstance(value, list):
        return [_strip_sensitive_keys(item) for item in value]
    return value


class FileEvaluationSummaryProvider:
    """Read the newest measured `experiments/<run>/metrics.json` if present."""

    def __init__(self, experiments_dir: Path) -> None:
        self._experiments_dir = experiments_dir

    def get_summary(self) -> dict[str, Any]:
        """Return measured summary fields or the documented empty state."""
        if not self._experiments_dir.is_dir():
            return _empty_evaluation_summary()
        candidates = sorted(
            self._experiments_dir.glob("*/metrics.json"),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        if not candidates:
            return _empty_evaluation_summary()
        try:
            loaded: Any = json.loads(candidates[0].read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ServiceUnavailableError(
                "Evaluation summary artifact could not be read"
            ) from exc
        if not isinstance(loaded, dict):
            raise ServiceUnavailableError("Evaluation summary artifact is invalid")
        cleaned = _strip_sensitive_keys(loaded)
        if not isinstance(cleaned, dict):
            raise ServiceUnavailableError("Evaluation summary artifact is invalid")
        result: dict[str, Any] = {str(key): value for key, value in cleaned.items()}
        result.setdefault("status", "measured")
        return result


def get_settings(request: Request) -> Settings:
    """Return the injected application settings."""
    return cast(Settings, request.app.state.settings)


def get_orchestrator(request: Request) -> Orchestrator:
    """Return the injected pipeline orchestrator."""
    return cast(Orchestrator, request.app.state.orchestrator)


def get_case_repository(request: Request) -> SQLiteCaseRepository:
    """Return the injected case repository."""
    return cast(SQLiteCaseRepository, request.app.state.cases)


def get_audit_repository(request: Request) -> SQLiteAuditRepository:
    """Return the injected audit repository."""
    return cast(SQLiteAuditRepository, request.app.state.audit)


def get_ambulance_repository(request: Request) -> SQLiteAmbulanceRepository:
    """Return the injected ambulance resource repository."""
    return cast(SQLiteAmbulanceRepository, request.app.state.ambulances)


def get_hospital_repository(request: Request) -> SQLiteHospitalRepository:
    """Return the injected hospital resource repository."""
    return cast(SQLiteHospitalRepository, request.app.state.hospitals)


def get_recommendation_repository(
    request: Request,
) -> SQLiteRecommendationRepository:
    """Return the injected recommendation repository."""
    return cast(SQLiteRecommendationRepository, request.app.state.recommendations)


def get_review_repository(request: Request) -> SQLiteReviewRepository:
    """Return the injected review repository."""
    return cast(SQLiteReviewRepository, request.app.state.reviews)


def get_route_repository(request: Request) -> SQLiteRouteRepository:
    """Return the injected route repository."""
    return cast(SQLiteRouteRepository, request.app.state.routes)


def get_emergency_service(request: Request) -> EmergencyService:
    """Return the injected emergency application service."""
    return cast(EmergencyService, request.app.state.emergency_service)


def get_evaluation_provider(request: Request) -> EvaluationSummaryProvider:
    """Return the injected evaluation summary provider."""
    return cast(EvaluationSummaryProvider, request.app.state.evaluation_provider)


def get_correlation_id(request: Request) -> str:
    """Return the request correlation ID assigned by middleware."""
    value = getattr(request.state, "correlation_id", "")
    return str(value) if value else ""


__all__ = [
    "EvaluationSummaryProvider",
    "FileEvaluationSummaryProvider",
    "get_ambulance_repository",
    "get_audit_repository",
    "get_case_repository",
    "get_correlation_id",
    "get_emergency_service",
    "get_evaluation_provider",
    "get_hospital_repository",
    "get_orchestrator",
    "get_recommendation_repository",
    "get_review_repository",
    "get_route_repository",
    "get_settings",
]
