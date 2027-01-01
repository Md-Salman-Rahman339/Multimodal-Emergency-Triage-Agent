"""FastAPI application factory, dependency wiring, middleware and health route."""

from __future__ import annotations

import logging
import sqlite3
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast
from uuid import uuid4

from fastapi import FastAPI, Request
from starlette.responses import Response

from triage.api.deps import (
    EvaluationSummaryProvider,
    FileEvaluationSummaryProvider,
)
from triage.api.errors import register_exception_handlers
from triage.api.routes import audit as audit_routes
from triage.api.routes import emergency as emergency_routes
from triage.api.routes import evaluation as evaluation_routes
from triage.api.routes import resources as resource_routes
from triage.api.routes import reviews as review_routes
from triage.api.schemas import HealthResponse
from triage.api.services import EmergencyService
from triage.config.settings import Settings
from triage.core.exceptions import ServiceUnavailableError
from triage.core.models import CaseRecord, OrchestrationResult
from triage.core.protocols import Orchestrator
from triage.safety.review import GuardedAuditRepository, GuardedReviewRepository
from triage.storage.audit import SQLiteAuditRepository
from triage.storage.db import connect, init_db
from triage.storage.repository import (
    SQLiteAmbulanceRepository,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteProtocolRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
)

logger = logging.getLogger("triage.api.main")


class _UnavailableOrchestrator:
    """Default safe orchestrator used until Member 3 integration is wired."""

    def process(self, case: CaseRecord) -> OrchestrationResult:
        del case
        raise ServiceUnavailableError("Orchestrator integration is not configured")

    def recompute(self, case_id: str) -> OrchestrationResult:
        del case_id
        raise ServiceUnavailableError("Orchestrator integration is not configured")


def create_app(
    *,
    settings: Settings,
    orchestrator: Orchestrator,
    cases: SQLiteCaseRepository,
    audit: SQLiteAuditRepository,
    ambulances: SQLiteAmbulanceRepository | None = None,
    hospitals: SQLiteHospitalRepository | None = None,
    recommendations: SQLiteRecommendationRepository | None = None,
    reviews: SQLiteReviewRepository | None = None,
    routes: SQLiteRouteRepository | None = None,
    evaluation_provider: EvaluationSummaryProvider | None = None,
    experiments_dir: Path | None = None,
    audio_temp_dir: Path | None = None,
    index_loaded: bool = False,
    startup_tasks: Sequence[Callable[[], object]] = (),
) -> FastAPI:
    """Create the FastAPI application with explicit dependency injection."""
    logging.getLogger("triage").setLevel(settings.log_level)
    ambulance_repo = ambulances or SQLiteAmbulanceRepository(settings.db_path)
    hospital_repo = hospitals or SQLiteHospitalRepository(settings.db_path)
    recommendation_repo = recommendations or SQLiteRecommendationRepository(
        settings.db_path
    )
    review_repo = reviews or SQLiteReviewRepository(settings.db_path)
    guarded_audit = (
        audit
        if isinstance(audit, GuardedAuditRepository)
        else GuardedAuditRepository(audit)
    )
    guarded_reviews = (
        review_repo
        if isinstance(review_repo, GuardedReviewRepository)
        else GuardedReviewRepository(review_repo, cases)
    )
    route_repo = routes or SQLiteRouteRepository(settings.db_path)
    protocol_repo = SQLiteProtocolRepository(settings.db_path)
    summary_provider = evaluation_provider or FileEvaluationSummaryProvider(
        experiments_dir or Path("experiments")
    )
    audio_dir = audio_temp_dir or Path(tempfile.gettempdir()) / "triage_audio"

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        init_db(settings.db_path)
        for startup_task in startup_tasks:
            startup_task()
        yield

    app = FastAPI(
        title="Multimodal Emergency Triage Agent (Academic Simulation)",
        version="0.1.0",
        description=(
            "Academic simulation only. Not for real emergencies, diagnosis, "
            "treatment or dispatch. Human review is required."
        ),
        lifespan=lifespan,
    )

    app.state.settings = settings
    app.state.orchestrator = orchestrator
    app.state.cases = cases
    app.state.audit = guarded_audit
    app.state.ambulances = ambulance_repo
    app.state.hospitals = hospital_repo
    app.state.recommendations = recommendation_repo
    app.state.reviews = guarded_reviews
    app.state.routes = route_repo
    app.state.evaluation_provider = summary_provider
    app.state.audio_temp_dir = audio_dir
    app.state.index_loaded = index_loaded
    app.state.emergency_service = EmergencyService(
        settings=settings,
        orchestrator=orchestrator,
        cases=cases,
        audit=cast(SQLiteAuditRepository, guarded_audit),
        recommendations=recommendation_repo,
        routes=route_repo,
        reviews=cast(SQLiteReviewRepository, guarded_reviews),
        protocols=protocol_repo,
        hospitals=hospital_repo,
        audio_temp_dir=audio_dir,
    )

    @app.middleware("http")
    async def add_correlation_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        correlation_id = request.headers.get("X-Correlation-ID", "").strip() or str(
            uuid4()
        )
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Correlation-ID"] = correlation_id
        return response

    register_exception_handlers(app)
    api_prefix = "/api"
    app.include_router(emergency_routes.router, prefix=api_prefix, tags=["emergency"])
    app.include_router(resource_routes.router, prefix=api_prefix, tags=["resources"])
    app.include_router(review_routes.router, prefix=api_prefix, tags=["reviews"])
    app.include_router(audit_routes.router, prefix=api_prefix, tags=["audit"])
    app.include_router(evaluation_routes.router, prefix=api_prefix, tags=["evaluation"])

    @app.get(
        "/api/health",
        response_model=HealthResponse,
        tags=["health"],
    )
    def health() -> HealthResponse:
        db_status = "ok"
        connection: sqlite3.Connection | None = None
        try:
            connection = connect(settings.db_path)
            connection.execute("SELECT 1").fetchone()
        except sqlite3.Error:
            logger.exception("Health check database probe failed")
            db_status = "error"
        finally:
            if connection is not None:
                connection.close()
        loaded_value = getattr(orchestrator, "index_loaded", index_loaded)
        return HealthResponse(
            status="ok" if db_status == "ok" else "error",
            db=db_status,
            index_loaded=bool(loaded_value),
        )

    return app


def _default_app() -> FastAPI:
    from triage.bootstrap import build_default_application

    return build_default_application(Settings())


app = _default_app()

__all__ = ["app", "create_app"]
