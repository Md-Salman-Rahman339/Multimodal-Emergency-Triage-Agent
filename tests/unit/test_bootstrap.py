"""Tests for the real backend runtime composition root."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from triage.bootstrap import build_runtime
from triage.config.settings import Settings
from triage.core.enums import CaseStatus, InputType
from triage.core.models import CaseRecord
from triage.nlp import RegexExtractor
from triage.storage.repository import SQLiteCaseRepository, SQLiteProtocolRepository

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        db_path=tmp_path / "runtime.sqlite3",
        data_dir=DATA_DIR,
        embedding_backend="hash",
        protocol_include_drafts=True,
        auto_seed_data=True,
        top_k=4,
    )


def test_build_runtime_seeds_database_and_wires_real_services(
    tmp_path: Path,
) -> None:
    settings = _settings(tmp_path)
    runtime = build_runtime(settings)
    assert runtime.index_loaded is True
    assert runtime.graph.node_count == 36
    assert len(runtime.ambulances) == 8
    assert len(runtime.hospitals) == 5
    assert len(runtime.protocol_index.documents) == 6
    assert len(runtime.protocol_index.chunks) > 0
    assert isinstance(runtime.extractor, RegexExtractor)
    assert runtime.retriever.retrieve("chest pain", top_k=2)
    assert runtime.ambulance_service.catalog
    assert runtime.hospital_service.catalog
    assert runtime.location_aliases["mirpur 10"] == "mirpur_10"
    protocol_repo = SQLiteProtocolRepository(settings.db_path)
    assert len(protocol_repo.list_documents()) == 6
    assert (
        protocol_repo.get_chunk(runtime.protocol_index.chunks[0].chunk_id) is not None
    )


def test_built_runtime_processes_text_end_to_end(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    runtime = build_runtime(settings)
    cases = SQLiteCaseRepository(settings.db_path)
    now = datetime.now(timezone.utc)
    case = CaseRecord(
        case_id="runtime-text-case",
        input_type=InputType.TEXT,
        status=CaseStatus.RECEIVED,
        raw_text="মিরপুর ১০ এ একজন ৬৫ বছরের মানুষের বুকে ব্যথা হচ্ছে।",
        created_at=now,
        updated_at=now,
    )
    cases.create(case)
    result = runtime.orchestrator.process(case)
    assert result.status is CaseStatus.PENDING_REVIEW
    assert result.draft.requires_human_review is True
    assert result.safety.requires_review is True
    fields = result.draft.extracted_fields
    assert fields.location_node_id == "mirpur_10"
    assert fields.age_years == 65
    assert "chest_pain" in fields.reported_symptoms
    assert result.draft.sources
    assert result.draft.ambulance is not None
    assert result.draft.ambulance.selected_ambulance_id is not None
    assert result.draft.ambulance.selected_route is not None
    assert result.draft.ambulance.selected_route.found is True
    assert result.draft.hospitals is not None
    assert result.draft.hospitals.ranked
    ranked_ids = [item.hospital_id for item in result.draft.hospitals.ranked]
    assert "hosp-001" in ranked_ids
    assert "hosp-003" in {item.resource_id for item in result.draft.hospitals.excluded}
    assert "SR-21" in result.safety.rule_ids
    stored = cases.get(case.case_id)
    assert stored is not None
    assert stored.status is CaseStatus.PENDING_REVIEW


def test_build_runtime_auto_seed_is_idempotent(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    first = build_runtime(settings)
    second = build_runtime(settings)
    assert first.graph.edge_count == second.graph.edge_count == 135
    assert len(second.ambulances) == 8
    assert len(second.hospitals) == 5
    assert len(second.protocol_index.documents) == 6


def test_build_runtime_surfaces_missing_fixture_data(
    tmp_path: Path,
) -> None:
    from triage.core.exceptions import ServiceUnavailableError

    settings = Settings(
        _env_file=None,
        db_path=tmp_path / "missing.sqlite3",
        data_dir=tmp_path / "missing-data",
        embedding_backend="hash",
        auto_seed_data=True,
    )
    with pytest.raises(ServiceUnavailableError):
        build_runtime(settings)
