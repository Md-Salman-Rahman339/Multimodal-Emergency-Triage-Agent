"""Composition root building the real backend runtime from synthetic fixtures.

Wires the deterministic extraction, protocol retrieval, graph routing, resource
services, safety validation and SQLite repositories into ``TriageOrchestrator``.
The default embedder is the deterministic offline hash embedder; configure
``EMBEDDING_BACKEND=e5`` for the multilingual E5 model. Hybrid LLM extraction is
used only when valid ``LLM_*`` provider/model/key settings are configured and
otherwise falls back to the deterministic regex extractor.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI

from triage.agent import TriageOrchestrator
from triage.agent.schemas import ExtractorProtocol
from triage.config.settings import Settings
from triage.core.exceptions import ServiceUnavailableError, TriageValidationError
from triage.core.models import (
    AmbulanceInfo,
    CaseRecord,
    HospitalInfo,
    OrchestrationResult,
)
from triage.llm.client import LLMError
from triage.llm.provider_factory import create_llm_client
from triage.nlp import HybridExtractor, RegexExtractor, load_location_aliases
from triage.rag import (
    E5Embedder,
    FAISSRetriever,
    HashFakeEmbedder,
    ProtocolIndex,
    build_protocol_index,
    persist_protocol_index,
)
from triage.resources import AmbulanceService, HospitalService
from triage.routing import AStarDijkstraComparator, Graph
from triage.storage import (
    SQLiteAmbulanceRepository,
    SQLiteAuditRepository,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
    ensure_seeded_database,
)
from triage.storage.seed import SeedDataError

logger = logging.getLogger("triage.bootstrap")


@dataclass(frozen=True)
class BackendRuntime:
    """Fully wired backend runtime used by the default application."""

    settings: Settings
    graph: Graph
    extractor: ExtractorProtocol
    protocol_index: ProtocolIndex
    retriever: FAISSRetriever
    ambulance_service: AmbulanceService
    hospital_service: HospitalService
    route_comparator: AStarDijkstraComparator
    orchestrator: TriageOrchestrator
    ambulances: tuple[AmbulanceInfo, ...]
    hospitals: tuple[HospitalInfo, ...]
    location_aliases: dict[str, str]
    index_loaded: bool = True


def _build_extractor(settings: Settings, aliases_path: Path) -> ExtractorProtocol:
    try:
        llm_client = create_llm_client(settings)
    except LLMError:
        return RegexExtractor(aliases_path=aliases_path)
    logger.info(
        "LLM extraction configured with provider=%s model=%s",
        settings.llm_provider,
        settings.llm_model,
    )
    return HybridExtractor(llm_client, aliases_path=aliases_path)


def _build_location_alias_map(settings: Settings) -> dict[str, str]:
    aliases_path = settings.graph_dir / "location_aliases.json"
    loaded = load_location_aliases(aliases_path)
    return {alias: value[0] for alias, value in loaded.items()}


def _load_graph(settings: Settings) -> Graph:
    try:
        return Graph.from_sqlite(settings.db_path)
    except TriageValidationError:
        logger.info(
            "SQLite road graph is empty; loading synthetic CSV graph from %s",
            settings.graph_dir,
        )
        return Graph.from_data_dir(settings.data_dir)


def build_runtime(settings: Settings) -> BackendRuntime:
    """Build the complete backend runtime for ``settings``.

    Seeds synthetic fixtures when enabled and resources are absent, persists
    protocol chunks for citation foreign keys, and wires all deterministic
    services into the real ``TriageOrchestrator``.
    """
    from triage.storage.db import init_db

    init_db(settings.db_path)
    if settings.auto_seed_data:
        try:
            summary = ensure_seeded_database(settings.db_path, settings.data_dir)
        except (SeedDataError, OSError, ValueError) as exc:
            raise ServiceUnavailableError(
                "Synthetic fixture data could not be loaded"
            ) from exc
        if summary is not None:
            logger.info("Seeded synthetic fixtures: %s", summary)

    graph = _load_graph(settings)
    ambulance_repo = SQLiteAmbulanceRepository(settings.db_path)
    hospital_repo = SQLiteHospitalRepository(settings.db_path)
    ambulances = tuple(ambulance_repo.list())
    hospitals = tuple(hospital_repo.list())
    ambulance_service = AmbulanceService(graph=graph, ambulances=ambulances)
    hospital_service = HospitalService(graph=graph, hospitals=hospitals)
    route_comparator = AStarDijkstraComparator(graph=graph)

    aliases_path = settings.graph_dir / "location_aliases.json"
    extractor = _build_extractor(settings, aliases_path)
    location_aliases = _build_location_alias_map(settings)

    embedder = (
        E5Embedder(settings.embedding_model)
        if settings.embedding_backend == "e5"
        else HashFakeEmbedder()
    )
    protocol_index = build_protocol_index(
        corpus_dir=settings.protocols_dir,
        embedder=embedder,
        include_drafts=settings.protocol_include_drafts,
    )
    persist_protocol_index(settings.db_path, protocol_index)

    case_repo = SQLiteCaseRepository(settings.db_path)
    audit_repo = SQLiteAuditRepository(settings.db_path)
    recommendation_repo = SQLiteRecommendationRepository(settings.db_path)
    orchestrator = TriageOrchestrator(
        extractor=extractor,
        retriever=protocol_index.retriever,
        ambulance_service=ambulance_service,
        hospital_service=hospital_service,
        route_comparator=route_comparator,
        asr_adapter=None,
        case_repo=case_repo,
        audit_repo=audit_repo,
        recommendation_repo=recommendation_repo,
        location_aliases=location_aliases,
        valid_graph_node_ids=graph.node_ids(),
        ambulance_catalog=ambulance_service.catalog,
        hospital_catalog=hospital_service.catalog,
        max_audio_seconds=settings.max_audio_seconds,
        escalation_confidence_threshold=settings.escalation_confidence_threshold,
        top_k=min(settings.top_k, 10),
        allow_llm_explanation=settings.allow_llm_explanation,
    )
    return BackendRuntime(
        settings=settings,
        graph=graph,
        extractor=extractor,
        protocol_index=protocol_index,
        retriever=protocol_index.retriever,
        ambulance_service=ambulance_service,
        hospital_service=hospital_service,
        route_comparator=route_comparator,
        orchestrator=orchestrator,
        ambulances=ambulances,
        hospitals=hospitals,
        location_aliases=location_aliases,
        index_loaded=True,
    )


class LazyBackendRuntime:
    """Thread-safe lazy proxy initializing the real runtime at app startup."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.RLock()
        self._runtime: BackendRuntime | None = None

    @property
    def index_loaded(self) -> bool:
        """Whether the runtime has been initialized and its index is loaded."""
        runtime = self._runtime
        return bool(runtime is not None and runtime.index_loaded)

    @property
    def runtime(self) -> BackendRuntime | None:
        """Return the initialized runtime, if any (diagnostics/tests)."""
        return self._runtime

    def initialize(self) -> BackendRuntime:
        """Build the runtime once; subsequent calls return the same instance."""
        with self._lock:
            if self._runtime is None:
                self._runtime = build_runtime(self._settings)
            return self._runtime

    def process(self, case: CaseRecord) -> OrchestrationResult:
        """Delegate processing to the initialized real orchestrator."""
        return self.initialize().orchestrator.process(case)

    def recompute(self, case_id: str) -> OrchestrationResult:
        """Delegate recomputation to the initialized real orchestrator."""
        return self.initialize().orchestrator.recompute(case_id)


def build_default_application(
    settings: Settings | None = None,
    *,
    experiments_dir: Path | None = None,
) -> FastAPI:
    """Build the FastAPI application wired to the real backend runtime."""
    from triage.api.main import create_app as _create_app

    resolved = settings or Settings()
    lazy_runtime = LazyBackendRuntime(resolved)
    return _create_app(
        settings=resolved,
        orchestrator=lazy_runtime,
        cases=SQLiteCaseRepository(resolved.db_path),
        audit=SQLiteAuditRepository(resolved.db_path),
        ambulances=SQLiteAmbulanceRepository(resolved.db_path),
        hospitals=SQLiteHospitalRepository(resolved.db_path),
        recommendations=SQLiteRecommendationRepository(resolved.db_path),
        reviews=SQLiteReviewRepository(resolved.db_path),
        routes=SQLiteRouteRepository(resolved.db_path),
        experiments_dir=experiments_dir,
        startup_tasks=(lazy_runtime.initialize,),
    )


__all__ = [
    "BackendRuntime",
    "LazyBackendRuntime",
    "build_default_application",
    "build_runtime",
]
