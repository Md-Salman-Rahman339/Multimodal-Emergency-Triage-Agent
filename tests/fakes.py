"""Deterministic offline fakes and test application builder for backend tests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar
from uuid import uuid4

from fastapi import FastAPI
from pydantic import BaseModel

from triage.api.deps import EvaluationSummaryProvider
from triage.api.main import create_app
from triage.config.settings import Settings
from triage.core.enums import (
    Breathing,
    CaseStatus,
    Consciousness,
    InputType,
    RecommendationStatus,
)
from triage.core.exceptions import InternalError, NotFoundError
from triage.core.models import (
    AmbulanceRecommendation,
    AuditEvent,
    CaseRecord,
    HospitalRecommendation,
    OrchestrationResult,
    PatientFields,
    Recommendation,
    RecommendationDraft,
    RetrievedChunk,
    SafetyResult,
    TranscriptResult,
)
from triage.speech.audio import AudioInput
from triage.storage.audit import SQLiteAuditRepository
from triage.storage.db import init_db, utc_now
from triage.storage.repository import (
    SQLiteAmbulanceRepository,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
)


class FakeOrchestrator:
    """Deterministic orchestrator double for API and integration tests."""

    def __init__(
        self,
        *,
        cases: SQLiteCaseRepository,
        audit: SQLiteAuditRepository,
        recommendations: SQLiteRecommendationRepository,
        fields: PatientFields | None = None,
        sources: list[RetrievedChunk] | None = None,
        ambulance: AmbulanceRecommendation | None = None,
        hospitals: HospitalRecommendation | None = None,
        process_error: Exception | None = None,
        recompute_error: Exception | None = None,
    ) -> None:
        self._cases = cases
        self._audit = audit
        self._recommendations = recommendations
        self.fields = fields or PatientFields(
            location_text="Synthetic Mirpur Area",
            reported_symptoms=["chest_pain"],
            age_years=45,
            consciousness=Consciousness.CONSCIOUS,
            breathing=Breathing.DIFFICULT,
        )
        self.sources = sources or []
        self.ambulance = ambulance
        self.hospitals = hospitals
        self.process_error = process_error
        self.recompute_error = recompute_error

    def _draft(self, fields: PatientFields, summary: str) -> RecommendationDraft:
        return RecommendationDraft(
            summary=summary,
            extracted_fields=fields,
            sources=list(self.sources),
            ambulance=self.ambulance,
            hospitals=self.hospitals,
            flags=["requires_review"],
        )

    def process(self, case: CaseRecord) -> OrchestrationResult:
        """Simulate the deterministic pipeline with persisted DB side effects."""
        if self.process_error is not None:
            raise self.process_error
        self._cases.set_status(case.case_id, CaseStatus.PROCESSING)
        self._cases.save_fields(case.case_id, self.fields)
        if case.input_type is InputType.AUDIO:
            self._cases.save_transcript(
                case.case_id,
                "Synthetic fake ASR transcript.",
                {"model_name": "fake-asr", "language": "bn"},
            )
        self._audit.append(
            AuditEvent(
                case_id=case.case_id,
                event_type="case_received",
                actor="system",
                payload={"input_type": case.input_type.value},
            )
        )
        if case.input_type is InputType.AUDIO:
            self._audit.append(
                AuditEvent(
                    case_id=case.case_id,
                    event_type="asr_completed",
                    actor="agent",
                    payload={"model_name": "fake-asr"},
                )
            )
        for event_type, actor in (
            ("fields_extracted", "agent"),
            ("protocols_retrieved", "agent"),
            ("resources_filtered", "agent"),
            ("route_computed", "agent"),
            ("safety_validated", "agent"),
        ):
            self._audit.append(
                AuditEvent(
                    case_id=case.case_id,
                    event_type=event_type,
                    actor=actor,
                    payload={"synthetic": True},
                )
            )
        self._cases.set_status(case.case_id, CaseStatus.PENDING_REVIEW)
        now = utc_now()
        recommendation = Recommendation(
            recommendation_id=str(uuid4()),
            case_id=case.case_id,
            status=RecommendationStatus.PENDING_REVIEW,
            summary="Synthetic fake recommendation draft.",
            reasons=["deterministic fake tool result"],
            flags=["requires_review"],
            model_info={"mode": "fake"},
            created_at=now,
            updated_at=now,
        )
        self._recommendations.save(recommendation)
        self._audit.append(
            AuditEvent(
                case_id=case.case_id,
                event_type="recommendation_created",
                actor="agent",
                payload={"recommendation_id": recommendation.recommendation_id},
            )
        )
        stored = self._cases.get(case.case_id)
        if stored is None:
            raise InternalError("Fake orchestrator created a case that vanished")
        return OrchestrationResult(
            case_id=case.case_id,
            draft=self._draft(self.fields, recommendation.summary),
            safety=SafetyResult(
                flags=["requires_review"],
                requires_review=True,
                rule_ids=["SR-21"],
            ),
            audit_events=self._audit.list_for_case(case.case_id),
            status=stored.status,
        )

    def recompute(self, case_id: str) -> OrchestrationResult:
        """Simulate recommendation recomputation after operator edits."""
        if self.recompute_error is not None:
            raise self.recompute_error
        existing = self._cases.get(case_id)
        if existing is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        fields = existing.patient_fields or self.fields
        now = utc_now()
        recommendation = Recommendation(
            recommendation_id=str(uuid4()),
            case_id=case_id,
            status=RecommendationStatus.PENDING_REVIEW,
            summary="Synthetic fake recommendation draft (recomputed).",
            reasons=["deterministic fake tool result"],
            flags=["requires_review"],
            model_info={"mode": "fake", "recomputed": True},
            created_at=now,
            updated_at=now,
        )
        self._recommendations.save(recommendation)
        self._audit.append(
            AuditEvent(
                case_id=case_id,
                event_type="recommendation_created",
                actor="agent",
                payload={"recommendation_id": recommendation.recommendation_id},
            )
        )
        stored = self._cases.get(case_id)
        if stored is None:
            raise InternalError("Case disappeared during recompute")
        return OrchestrationResult(
            case_id=case_id,
            draft=self._draft(fields, recommendation.summary),
            safety=SafetyResult(
                flags=["requires_review"],
                requires_review=True,
                rule_ids=["SR-21"],
            ),
            audit_events=self._audit.list_for_case(case_id),
            status=stored.status,
        )


TModel = TypeVar("TModel", bound=BaseModel)


class FakeASRService:
    """Deterministic offline ASR adapter used by unit and integration tests."""

    def __init__(
        self,
        transcript: str = "মিরপুর ১০ এলাকায় বুকে ব্যথা।",
        *,
        language: str | None = "bn",
        language_probability: float | None = 0.95,
        duration_sec: float = 4.2,
        runtime_ms: float = 12.5,
        model_name: str = "fake-whisper",
        status: str = "ok",
        error: str | None = None,
        raise_error: Exception | None = None,
    ) -> None:
        self.transcript = transcript
        self.language = language
        self.language_probability = language_probability
        self.duration_sec = duration_sec
        self.runtime_ms = runtime_ms
        self.model_name = model_name
        self.status = status
        self.error = error
        self.raise_error = raise_error
        self.calls: list[dict[str, Any]] = []

    def transcribe(
        self,
        audio_ref: str | AudioInput,
        *,
        language: str | None = "bn",
        vad_filter: bool = False,
    ) -> TranscriptResult:
        """Return a fixed transcript or raise the configured error."""
        self.calls.append(
            {
                "audio_ref": audio_ref
                if isinstance(audio_ref, str)
                else "<AudioInput>",
                "language": language,
                "vad_filter": vad_filter,
            }
        )
        if self.raise_error is not None:
            raise self.raise_error
        text = self.transcript if self.status == "ok" else ""
        return TranscriptResult(
            text=text,
            language=language if language is not None else self.language,
            language_probability=self.language_probability,
            duration_sec=self.duration_sec,
            runtime_ms=self.runtime_ms,
            model_name=self.model_name,
            status=self.status,  # type: ignore[arg-type]
            error=self.error,
        )


class FakeLLMClient:
    """Deterministic offline LLM client returning schema-validated responses."""

    def __init__(
        self,
        response: Any = None,
        *,
        error: Exception | None = None,
        response_factory: Callable[[type[BaseModel], str, str], Any] | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.response_factory = response_factory
        self.calls: list[dict[str, str]] = []

    @classmethod
    def failing(cls, error: Exception) -> FakeLLMClient:
        """Create a fake client that raises ``error`` on every call."""
        return cls(error=error)

    def complete_json(self, *, system: str, user: str, schema: type[TModel]) -> TModel:
        """Validate and return the configured response, or raise ``error``."""
        self.calls.append({"system": system, "user": user, "schema": schema.__name__})
        if self.error is not None:
            raise self.error
        payload: Any
        if self.response_factory is not None:
            payload = self.response_factory(schema, system, user)
        else:
            payload = self.response
        if payload is None:
            payload = {}
        if isinstance(payload, schema):
            return payload
        if isinstance(payload, BaseModel):
            payload = payload.model_dump()
        return schema.model_validate(payload)


@dataclass
class TestBackend:
    """Container exposing test application and its injected dependencies."""

    __test__ = False

    settings: Settings
    cases: SQLiteCaseRepository
    audit: SQLiteAuditRepository
    ambulances: SQLiteAmbulanceRepository
    hospitals: SQLiteHospitalRepository
    recommendations: SQLiteRecommendationRepository
    reviews: SQLiteReviewRepository
    routes: SQLiteRouteRepository
    orchestrator: FakeOrchestrator
    app: FastAPI
    audio_dir: Path


def build_backend(
    tmp_path: Path,
    *,
    max_upload_mb: int = 2,
    index_loaded: bool = True,
    fields: PatientFields | None = None,
    sources: list[RetrievedChunk] | None = None,
    ambulance: AmbulanceRecommendation | None = None,
    hospitals: HospitalRecommendation | None = None,
    process_error: Exception | None = None,
    recompute_error: Exception | None = None,
    evaluation_provider: EvaluationSummaryProvider | None = None,
) -> TestBackend:
    """Build a temporary SQLite backend with a deterministic fake orchestrator."""
    settings = Settings(
        _env_file=None,
        db_path=tmp_path / "triage.sqlite3",
        max_upload_mb=max_upload_mb,
    )
    init_db(settings.db_path)
    cases = SQLiteCaseRepository(settings.db_path)
    audit = SQLiteAuditRepository(settings.db_path)
    ambulances = SQLiteAmbulanceRepository(settings.db_path)
    hospitals_repo = SQLiteHospitalRepository(settings.db_path)
    recommendations = SQLiteRecommendationRepository(settings.db_path)
    reviews = SQLiteReviewRepository(settings.db_path)
    routes = SQLiteRouteRepository(settings.db_path)
    audio_dir = tmp_path / "audio"
    orchestrator = FakeOrchestrator(
        cases=cases,
        audit=audit,
        recommendations=recommendations,
        fields=fields,
        sources=sources,
        ambulance=ambulance,
        hospitals=hospitals,
        process_error=process_error,
        recompute_error=recompute_error,
    )
    app = create_app(
        settings=settings,
        orchestrator=orchestrator,
        cases=cases,
        audit=audit,
        ambulances=ambulances,
        hospitals=hospitals_repo,
        recommendations=recommendations,
        reviews=reviews,
        routes=routes,
        evaluation_provider=evaluation_provider,
        experiments_dir=tmp_path / "experiments",
        audio_temp_dir=audio_dir,
        index_loaded=index_loaded,
    )
    return TestBackend(
        settings=settings,
        cases=cases,
        audit=audit,
        ambulances=ambulances,
        hospitals=hospitals_repo,
        recommendations=recommendations,
        reviews=reviews,
        routes=routes,
        orchestrator=orchestrator,
        app=app,
        audio_dir=audio_dir,
    )


__all__ = [
    "FakeASRService",
    "FakeLLMClient",
    "FakeOrchestrator",
    "TestBackend",
    "build_backend",
]
