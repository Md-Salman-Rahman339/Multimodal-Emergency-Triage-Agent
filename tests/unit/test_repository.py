"""Tests for SQLite repositories and review state transitions."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from triage.core.enums import (
    Algorithm,
    AmbulanceStatus,
    Breathing,
    CaseStatus,
    Consciousness,
    ExtractionMethod,
    HospitalStatus,
    InputType,
    RecommendationStatus,
    ReviewDecision,
    VehicleType,
)
from triage.core.exceptions import (
    ConflictError,
    NotFoundError,
    TriageValidationError,
)
from triage.core.models import (
    AmbulanceInfo,
    CaseRecord,
    HospitalInfo,
    PatientFields,
    Recommendation,
    RouteResult,
)
from triage.storage.audit import SQLiteAuditRepository
from triage.storage.db import connect, init_db, transaction
from triage.storage.repository import (
    ProtocolChunkRecord,
    ProtocolDocumentRecord,
    RecommendationHospitalRecord,
    RecommendationSourceRecord,
    SQLiteAmbulanceRepository,
    SQLiteCaseRepository,
    SQLiteHospitalRepository,
    SQLiteProtocolRepository,
    SQLiteRecommendationRepository,
    SQLiteReviewRepository,
    SQLiteRouteRepository,
)

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
LATER = NOW + timedelta(minutes=5)


def _database(tmp_path: Path) -> Path:
    db_path = tmp_path / "triage.sqlite3"
    init_db(db_path)
    return db_path


def _fields(**overrides: object) -> PatientFields:
    data: dict[str, object] = {
        "location_text": "Mirpur 10",
        "location_node_id": None,
        "reported_symptoms": ["chest_pain"],
        "age_years": 45,
        "consciousness": Consciousness.CONSCIOUS,
        "breathing": Breathing.DIFFICULT,
    }
    data.update(overrides)
    return PatientFields(**data)


def _case(**overrides: object) -> CaseRecord:
    data: dict[str, object] = {
        "case_id": "case-001",
        "input_type": InputType.TEXT,
        "status": CaseStatus.RECEIVED,
        "raw_text": "Synthetic Bangla emergency description.",
        "created_at": NOW,
        "updated_at": NOW,
    }
    data.update(overrides)
    return CaseRecord(**data)


def _insert_nodes(db_path: Path, node_ids: tuple[str, ...] = ("n1", "n2")) -> None:
    connection = connect(db_path)
    try:
        with transaction(connection):
            connection.executemany(
                """
                INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
                VALUES (?, ?, 'Synthetic', 23.8, 90.36)
                """,
                [(node_id, f"Synthetic Node {node_id}") for node_id in node_ids],
            )
    finally:
        connection.close()


def _recommendation(
    *,
    recommendation_id: str = "rec-001",
    case_id: str = "case-001",
    status: RecommendationStatus = RecommendationStatus.PENDING_REVIEW,
    created_at: datetime = NOW,
    updated_at: datetime = NOW,
) -> Recommendation:
    return Recommendation(
        recommendation_id=recommendation_id,
        case_id=case_id,
        status=status,
        summary="Synthetic draft recommendation.",
        reasons=["nearest eligible simulated ambulance"],
        flags=["requires_review"],
        created_at=created_at,
        updated_at=updated_at,
    )


def _pending_case_with_recommendation(db_path: Path, case_id: str = "case-001") -> None:
    SQLiteCaseRepository(db_path).create(
        _case(
            case_id=case_id,
            status=CaseStatus.PENDING_REVIEW,
            patient_fields=_fields(),
        )
    )
    SQLiteRecommendationRepository(db_path).save(
        _recommendation(
            recommendation_id=f"rec-{case_id}",
            case_id=case_id,
            status=RecommendationStatus.PENDING_REVIEW,
        )
    )


def test_case_repository_create_get_round_trip_and_duplicate(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    repository = SQLiteCaseRepository(db_path)
    case = _case(
        patient_fields=_fields(),
        asr_metadata={"model_name": "fake-asr", "duration_sec": 7.2},
        transcript="synthetic transcript",
    )

    stored = repository.create(case)

    assert stored.case_id == "case-001"
    assert stored.patient_fields == case.patient_fields
    assert stored.asr_metadata == {"model_name": "fake-asr", "duration_sec": 7.2}
    assert stored.created_at == NOW
    assert repository.get("case-001") == stored
    assert repository.get("unknown-case") is None

    with pytest.raises(ConflictError):
        repository.create(case)
    with pytest.raises(TriageValidationError):
        repository.create(
            _case(
                case_id="case-bad-node", patient_fields=_fields(location_node_id="n1")
            )
        )
    assert repository.get("case-bad-node") is None


def test_case_repository_preserves_optional_none_fields(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    repository = SQLiteCaseRepository(db_path)
    case = _case(case_id="case-minimal", raw_text=None)

    stored = repository.create(case)

    assert stored.raw_text is None
    assert stored.audio_ref is None
    assert stored.transcript is None
    assert stored.transcript_edited is None
    assert stored.patient_fields is None
    assert stored.asr_metadata is None


def test_case_repository_save_fields_updates_method_and_timestamp(
    tmp_path: Path,
) -> None:
    db_path = _database(tmp_path)
    _insert_nodes(db_path)
    repository = SQLiteCaseRepository(db_path)
    repository.create(_case())

    updated_fields = _fields(
        location_node_id="n1",
        reported_symptoms=["chest_pain", "breathing_difficulty"],
        consciousness=Consciousness.UNKNOWN,
        breathing=Breathing.UNKNOWN,
    )
    repository.save_fields("case-001", updated_fields, ExtractionMethod.OPERATOR)

    stored = repository.get("case-001")
    assert stored is not None
    assert stored.patient_fields is not None
    assert stored.patient_fields.reported_symptoms == [
        "chest_pain",
        "breathing_difficulty",
    ]
    assert stored.patient_fields.consciousness is Consciousness.UNKNOWN
    assert stored.patient_fields.missing_fields == [
        "consciousness",
        "breathing",
    ]
    assert stored.patient_fields.extraction_method is ExtractionMethod.OPERATOR
    assert stored.updated_at >= NOW

    with pytest.raises(NotFoundError):
        repository.save_fields("missing-case", updated_fields)


def test_case_repository_transcript_methods(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    repository = SQLiteCaseRepository(db_path)
    repository.create(_case(case_id="case-audio", input_type=InputType.AUDIO))

    repository.save_transcript(
        "case-audio",
        "Synthetic ASR transcript.",
        {"model_name": "fake-asr", "language": "bn"},
    )
    stored = repository.get("case-audio")
    assert stored is not None
    assert stored.transcript == "Synthetic ASR transcript."
    assert stored.asr_metadata == {"model_name": "fake-asr", "language": "bn"}

    repository.update_transcript("case-audio", "Operator corrected transcript.")
    stored = repository.get("case-audio")
    assert stored is not None
    assert stored.transcript_edited == "Operator corrected transcript."
    assert stored.transcript == "Synthetic ASR transcript."

    with pytest.raises(TriageValidationError):
        repository.update_transcript("case-audio", "   ")
    with pytest.raises(NotFoundError):
        repository.save_transcript("missing-case", "text")
    with pytest.raises(NotFoundError):
        repository.update_transcript("missing-case", "text")


def test_case_repository_status_transitions(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    repository = SQLiteCaseRepository(db_path)
    repository.create(_case(case_id="case-001"))
    repository.create(_case(case_id="case-failed"))

    repository.set_status("case-001", CaseStatus.PROCESSING)
    repository.set_status("case-001", CaseStatus.PENDING_REVIEW)
    assert repository.get("case-001").status is CaseStatus.PENDING_REVIEW

    with pytest.raises(ConflictError, match="review workflow"):
        repository.set_status("case-001", CaseStatus.APPROVED)
    with pytest.raises(ConflictError, match="review workflow"):
        repository.set_status("case-001", CaseStatus.REJECTED)
    with pytest.raises(ConflictError, match="Invalid case status transition"):
        repository.set_status("case-001", CaseStatus.RECEIVED)
    assert repository.get("case-001").status is CaseStatus.PENDING_REVIEW

    repository.set_status("case-failed", CaseStatus.FAILED)
    assert repository.get("case-failed").status is CaseStatus.FAILED
    with pytest.raises(ConflictError, match="Invalid case status transition"):
        repository.set_status("case-failed", CaseStatus.PROCESSING)

    with pytest.raises(NotFoundError):
        repository.set_status("missing-case", CaseStatus.PROCESSING)
    with pytest.raises(TriageValidationError):
        repository.set_status("case-001", "bogus")  # type: ignore[arg-type]


def test_case_repository_list_recent_and_limits(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    repository = SQLiteCaseRepository(db_path)
    for index, case_id in enumerate(("case-a", "case-b", "case-c")):
        repository.create(
            _case(
                case_id=case_id,
                created_at=NOW + timedelta(minutes=index),
                updated_at=NOW + timedelta(minutes=index),
                patient_fields=_fields(age_years=40 + index),
            )
        )

    recent = repository.list_recent(limit=2)

    assert [case.case_id for case in recent] == ["case-c", "case-b"]
    assert recent[0].patient_fields is not None
    assert recent[0].patient_fields.age_years == 42
    assert len(repository.list_recent()) == 3
    with pytest.raises(TriageValidationError):
        repository.list_recent(limit=0)
    with pytest.raises(TriageValidationError):
        repository.list_recent(limit=101)


def test_ambulance_repository_crud_and_filtering(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    _insert_nodes(db_path)
    repository = SQLiteAmbulanceRepository(db_path)
    ambulance = AmbulanceInfo(
        ambulance_id="amb-001",
        call_sign="AMB-001",
        status=AmbulanceStatus.AVAILABLE,
        node_id="n1",
        vehicle_type=VehicleType.ADVANCED,
        crew_count=3,
        speed_kmph=42.5,
        equipment=["oxygen", "defibrillator"],
        fuel_pct=80,
    )

    stored = repository.upsert(ambulance)
    second = repository.upsert(
        ambulance.model_copy(
            update={
                "ambulance_id": "amb-002",
                "call_sign": "AMB-002",
                "status": AmbulanceStatus.BUSY,
                "equipment": [],
            }
        )
    )

    assert stored == ambulance
    assert second.status is AmbulanceStatus.BUSY
    assert repository.get("amb-001") == ambulance
    assert repository.get("missing") is None
    assert [a.ambulance_id for a in repository.list()] == ["amb-001", "amb-002"]
    available = repository.list(status=AmbulanceStatus.AVAILABLE)
    assert [a.ambulance_id for a in available] == ["amb-001"]

    updated = repository.upsert(
        ambulance.model_copy(update={"status": AmbulanceStatus.OFFLINE, "fuel_pct": 10})
    )
    assert updated.status is AmbulanceStatus.OFFLINE
    assert updated.fuel_pct == 10

    with pytest.raises(TriageValidationError):
        repository.list(status="invalid")  # type: ignore[arg-type]
    with pytest.raises(ConflictError):
        repository.upsert(
            ambulance.model_copy(
                update={"ambulance_id": "amb-003", "node_id": "missing-node"}
            )
        )
    with pytest.raises(ConflictError):
        repository.upsert(ambulance.model_copy(update={"ambulance_id": "amb-003"}))


def test_hospital_repository_crud_and_facilities(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    _insert_nodes(db_path)
    repository = SQLiteHospitalRepository(db_path)
    hospital = HospitalInfo(
        hospital_id="hosp-001",
        name="Synthetic General Hospital",
        node_id="n1",
        ed_active=True,
        capacity=12,
        ed_beds_free=5,
        status=HospitalStatus.OPEN,
        facilities={"er_basic": True, "cardiac_care": False},
        latitude=23.81,
        longitude=90.37,
        notes="Synthetic fixture only.",
    )

    stored = repository.upsert(hospital)

    assert stored == hospital
    assert repository.get("hosp-001") == hospital
    assert repository.get("missing") is None
    assert repository.list() == [hospital]

    updated = repository.upsert(
        hospital.model_copy(
            update={
                "ed_beds_free": 2,
                "facilities": {"er_basic": True, "trauma": True},
            }
        )
    )
    assert updated.ed_beds_free == 2
    assert updated.facilities == {"er_basic": True, "trauma": True}

    second = repository.upsert(
        hospital.model_copy(
            update={
                "hospital_id": "hosp-002",
                "name": "Synthetic Second Hospital",
                "node_id": "n2",
                "facilities": {},
            }
        )
    )
    assert second.facilities == {}
    assert [item.hospital_id for item in repository.list()] == [
        "hosp-001",
        "hosp-002",
    ]

    with pytest.raises(ConflictError):
        repository.upsert(
            hospital.model_copy(
                update={"hospital_id": "hosp-003", "node_id": "missing-node"}
            )
        )
    with pytest.raises(ConflictError):
        repository.upsert(hospital.model_copy(update={"hospital_id": "hosp-003"}))


def test_route_repository_save_get_and_list(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    _insert_nodes(db_path)
    SQLiteCaseRepository(db_path).create(_case())
    repository = SQLiteRouteRepository(db_path)
    found = RouteResult(
        found=True,
        path_node_ids=["n1", "n2"],
        cost_min=6.5,
        distance_km=2.4,
        explored_nodes=2,
        runtime_ms=0.2,
    )
    unfound = RouteResult(found=False, explored_nodes=2, runtime_ms=0.1)

    first = repository.save(
        case_id="case-001",
        algorithm=Algorithm.ASTAR,
        origin_node_id="n1",
        destination_node_id="n2",
        result=found,
        route_id="route-001",
    )
    second = repository.save(
        case_id="case-001",
        algorithm=Algorithm.DIJKSTRA,
        origin_node_id="n1",
        destination_node_id="n2",
        result=unfound,
    )

    assert first.route_id == "route-001"
    assert repository.get("route-001") == first
    assert repository.get("missing") is None
    listed = repository.list_for_case("case-001")
    assert [route.route_id for route in listed] == ["route-001", second.route_id]
    assert listed[0].result == found
    assert listed[1].algorithm is Algorithm.DIJKSTRA
    assert listed[1].result.found is False

    with pytest.raises(NotFoundError):
        repository.save(
            case_id="missing-case",
            algorithm=Algorithm.ASTAR,
            origin_node_id="n1",
            destination_node_id="n2",
            result=found,
        )
    with pytest.raises(TriageValidationError):
        repository.save(
            case_id="case-001",
            algorithm=Algorithm.ASTAR,
            origin_node_id="missing",
            destination_node_id="n2",
            result=found,
        )
    with pytest.raises(TriageValidationError):
        repository.save(
            case_id="case-001",
            algorithm=Algorithm.ASTAR,
            origin_node_id="n1",
            destination_node_id="n2",
            result=found,
            route_id="route-001",
        )
    assert repository.list_for_case("unknown-case") == []


def test_protocol_repository_metadata_and_chunks(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    repository = SQLiteProtocolRepository(db_path)
    document = ProtocolDocumentRecord(
        doc_id="doc-001",
        title="Synthetic Protocol Reference",
        source_name="Synthetic academic corpus",
        source_url=None,
        approval_status="approved",
        checksum="abc123",
        added_at=NOW,
        notes="Synthetic fixture only.",
    )

    stored_document = repository.upsert_document(document)

    assert stored_document == document
    assert repository.get_document("doc-001") == document
    assert repository.get_document("missing") is None
    assert repository.list_documents() == [document]

    first_chunk = ProtocolChunkRecord(
        chunk_id="doc-001::c1",
        doc_id="doc-001",
        chunk_index=0,
        text="Synthetic chunk one.",
        token_count=4,
        metadata={"heading": "Overview"},
    )
    second_chunk = ProtocolChunkRecord(
        chunk_id="doc-001::c0",
        doc_id="doc-001",
        chunk_index=1,
        text="Synthetic chunk two.",
        token_count=4,
    )
    repository.upsert_chunk(second_chunk)
    repository.upsert_chunk(first_chunk)

    assert repository.get_chunk("doc-001::c1") == first_chunk
    chunks = repository.list_chunks("doc-001")
    assert [chunk.chunk_index for chunk in chunks] == [0, 1]
    assert chunks[0].metadata == {"heading": "Overview"}
    assert chunks[1].metadata == {}
    assert repository.list_chunks("missing-doc") == []

    with pytest.raises(TriageValidationError):
        repository.upsert_document(replace(document, approval_status="unreviewed"))
    with pytest.raises(TriageValidationError):
        repository.upsert_chunk(replace(first_chunk, doc_id="missing-doc"))


def test_recommendation_repository_records_rankings_and_sources(
    tmp_path: Path,
) -> None:
    db_path = _database(tmp_path)
    SQLiteCaseRepository(db_path).create(_case())
    _insert_nodes(db_path)
    hospital_repo = SQLiteHospitalRepository(db_path)
    for hospital_id, node_id in (("hosp-001", "n1"), ("hosp-002", "n2")):
        hospital_repo.upsert(
            HospitalInfo(
                hospital_id=hospital_id,
                name=f"Synthetic Hospital {hospital_id}",
                node_id=node_id,
                ed_active=True,
                capacity=12,
                ed_beds_free=5,
                status=HospitalStatus.OPEN,
            )
        )
    protocol_repo = SQLiteProtocolRepository(db_path)
    protocol_repo.upsert_document(
        ProtocolDocumentRecord(
            doc_id="doc-001",
            title="Synthetic Protocol Reference",
            source_name="Synthetic academic corpus",
            source_url=None,
            approval_status="approved",
            checksum="abc123",
            added_at=NOW,
        )
    )
    protocol_repo.upsert_chunk(
        ProtocolChunkRecord(
            chunk_id="doc-001::c1",
            doc_id="doc-001",
            chunk_index=0,
            text="Synthetic chunk.",
            token_count=2,
        )
    )
    repository = SQLiteRecommendationRepository(db_path)
    recommendation = _recommendation()

    saved = repository.save(recommendation)

    assert saved == recommendation
    assert repository.get("rec-001") == recommendation
    assert repository.get("missing") is None
    assert repository.get_latest_for_case("case-001") == recommendation
    assert repository.list_for_case("case-001") == [recommendation]

    updated = repository.save(
        recommendation.model_copy(
            update={
                "status": RecommendationStatus.APPROVED,
                "updated_at": LATER,
                "flags": [],
            }
        )
    )
    assert updated.status is RecommendationStatus.APPROVED
    assert updated.created_at == NOW
    assert repository.get_latest_for_case("case-001") == updated

    later_recommendation = _recommendation(
        recommendation_id="rec-000",
        created_at=LATER,
        updated_at=LATER,
        status=RecommendationStatus.PENDING_REVIEW,
    )
    repository.save(later_recommendation)
    latest = repository.get_latest_for_case("case-001")
    assert latest is not None
    assert latest.recommendation_id == "rec-000"
    assert [
        item.recommendation_id for item in repository.list_for_case("case-001")
    ] == [
        "rec-000",
        "rec-001",
    ]

    with pytest.raises(NotFoundError):
        repository.save(_recommendation(recommendation_id="rec-bad", case_id="missing"))

    repository.save_hospitals(
        [
            RecommendationHospitalRecord(
                recommendation_id="rec-001",
                hospital_id="hosp-001",
                rank=1,
                estimated_cost_min=9.2,
                eligible=True,
            ),
            RecommendationHospitalRecord(
                recommendation_id="rec-001",
                hospital_id="hosp-002",
                rank=2,
                estimated_cost_min=None,
                eligible=False,
                reason="no_capacity",
            ),
        ]
    )
    assert [entry.hospital_id for entry in repository.list_hospitals("rec-001")] == [
        "hosp-001",
        "hosp-002",
    ]
    assert repository.list_hospitals("rec-001")[1].eligible is False

    repository.save_hospitals(
        [
            RecommendationHospitalRecord(
                recommendation_id="rec-001",
                hospital_id="hosp-001",
                rank=1,
                estimated_cost_min=8.0,
                eligible=True,
            )
        ]
    )
    assert repository.list_hospitals("rec-001")[0].estimated_cost_min == 8.0
    with pytest.raises(TriageValidationError):
        repository.save_hospitals(
            [
                RecommendationHospitalRecord(
                    recommendation_id="rec-001",
                    hospital_id="hosp-002",
                    rank=2,
                    estimated_cost_min=None,
                    eligible=False,
                    reason=None,
                )
            ]
        )

    repository.save_sources(
        [
            RecommendationSourceRecord(
                recommendation_id="rec-001",
                chunk_id="doc-001::c1",
                similarity_score=0.87,
                rank=1,
                cited_text="Synthetic chunk.",
            )
        ]
    )
    sources = repository.list_sources("rec-001")
    assert len(sources) == 1
    assert sources[0].chunk_id == "doc-001::c1"
    assert sources[0].similarity_score == 0.87

    with pytest.raises(TriageValidationError):
        repository.save_sources(
            [
                RecommendationSourceRecord(
                    recommendation_id="rec-001",
                    chunk_id="missing-chunk",
                    similarity_score=0.5,
                    rank=1,
                )
            ]
        )


def test_review_repository_approve_updates_state_and_audit(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    _pending_case_with_recommendation(db_path)
    repository = SQLiteReviewRepository(db_path)

    assert repository.get_for_case("case-001") is None
    review = repository.record_decision(
        "case-001",
        ReviewDecision.APPROVED,
        " op-demo ",
        notes="Synthetic approval.",
        correlation_id="corr-review",
    )

    assert review.review_id is not None
    assert review.case_id == "case-001"
    assert review.decision is ReviewDecision.APPROVED
    assert review.reviewer == "op-demo"
    assert review.notes == "Synthetic approval."
    assert review.decided_at is not None
    assert repository.get_for_case("case-001") == review

    case = SQLiteCaseRepository(db_path).get("case-001")
    assert case is not None
    assert case.status is CaseStatus.APPROVED
    recommendation = SQLiteRecommendationRepository(db_path).get("rec-case-001")
    assert recommendation is not None
    assert recommendation.status is RecommendationStatus.APPROVED

    events = SQLiteAuditRepository(db_path).list_for_case("case-001")
    assert len(events) == 1
    assert events[0].event_type == "review_approved"
    assert events[0].actor == "operator:op-demo"
    assert events[0].seq == 1
    assert events[0].correlation_id == "corr-review"
    assert events[0].payload == {
        "decision": "approved",
        "recommendation_id": "rec-case-001",
        "review_id": review.review_id,
    }

    with pytest.raises(ConflictError):
        repository.record_decision("case-001", ReviewDecision.REJECTED, "op-other")
    assert repository.get_for_case("case-001") == review

    case_repo = SQLiteCaseRepository(db_path)
    with pytest.raises(ConflictError):
        case_repo.save_fields("case-001", _fields())
    with pytest.raises(ConflictError):
        case_repo.update_transcript("case-001", "edited")
    with pytest.raises(ConflictError):
        case_repo.set_status("case-001", CaseStatus.PROCESSING)


def test_review_repository_reject_and_validation_errors(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    _pending_case_with_recommendation(db_path, "case-reject")
    repository = SQLiteReviewRepository(db_path)

    review = repository.record_decision(
        "case-reject", ReviewDecision.REJECTED, "op-demo"
    )

    assert review.decision is ReviewDecision.REJECTED
    assert (
        SQLiteCaseRepository(db_path).get("case-reject").status is CaseStatus.REJECTED
    )
    assert (
        SQLiteRecommendationRepository(db_path).get("rec-case-reject").status
        is RecommendationStatus.REJECTED
    )
    events = SQLiteAuditRepository(db_path).list_for_case("case-reject")
    assert [event.event_type for event in events] == ["review_rejected"]

    with pytest.raises(NotFoundError):
        repository.record_decision("missing-case", ReviewDecision.APPROVED, "op-demo")
    with pytest.raises(TriageValidationError):
        repository.record_decision("case-reject", ReviewDecision.APPROVED, "   ")

    case_repo = SQLiteCaseRepository(db_path)
    case_repo.create(_case(case_id="case-received"))
    with pytest.raises(ConflictError, match="pending_review"):
        repository.record_decision("case-received", ReviewDecision.APPROVED, "op-demo")

    case_repo.create(
        _case(case_id="case-no-recommendation", status=CaseStatus.PENDING_REVIEW)
    )
    with pytest.raises(ConflictError, match="no recommendation"):
        repository.record_decision(
            "case-no-recommendation", ReviewDecision.APPROVED, "op-demo"
        )

    case_repo.create(_case(case_id="case-draft", status=CaseStatus.PENDING_REVIEW))
    SQLiteRecommendationRepository(db_path).save(
        _recommendation(
            recommendation_id="rec-draft",
            case_id="case-draft",
            status=RecommendationStatus.DRAFT,
        )
    )
    with pytest.raises(ConflictError, match="not pending review"):
        repository.record_decision("case-draft", ReviewDecision.APPROVED, "op-demo")


def test_concurrent_review_decisions_allow_only_one_winner(tmp_path: Path) -> None:
    db_path = _database(tmp_path)
    _pending_case_with_recommendation(db_path, "case-race")
    repository = SQLiteReviewRepository(db_path)

    def decide(decision: ReviewDecision) -> ReviewDecision | None:
        try:
            return repository.record_decision(
                "case-race", decision, f"operator-{decision.value}"
            ).decision
        except ConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(decide, ReviewDecision.APPROVED),
            executor.submit(decide, ReviewDecision.REJECTED),
        ]
        results = [future.result() for future in as_completed(futures)]

    winners = [result for result in results if result is not None]
    conflicts = [result for result in results if result is None]
    assert len(winners) == 1
    assert len(conflicts) == 1

    connection = connect(db_path)
    try:
        review_count = connection.execute(
            "SELECT COUNT(*) FROM human_reviews WHERE case_id = 'case-race'"
        ).fetchone()[0]
        audit_count = connection.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE case_id = 'case-race'"
        ).fetchone()[0]
        case_status = connection.execute(
            "SELECT status FROM emergency_cases WHERE case_id = 'case-race'"
        ).fetchone()[0]
        recommendation_status = connection.execute(
            "SELECT status FROM recommendations "
            "WHERE recommendation_id = 'rec-case-race'"
        ).fetchone()[0]
    finally:
        connection.close()

    assert review_count == 1
    assert audit_count == 1
    assert case_status == winners[0].value
    assert recommendation_status == winners[0].value
