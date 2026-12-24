"""Tests for ordered, append-only SQLite audit storage."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import pytest

from triage.core.exceptions import (
    ConflictError,
    NotFoundError,
    TriageValidationError,
)
from triage.core.models import AuditEvent
from triage.storage.audit import SQLiteAuditRepository, append_audit_event
from triage.storage.db import connect, init_db, transaction

TIMESTAMP = "2026-12-24T00:00:00Z"


def _init_database(tmp_path: Path) -> Path:
    db_path = tmp_path / "triage.sqlite3"
    init_db(db_path)
    return db_path


def _insert_case(db_path: Path, case_id: str = "case-001") -> None:
    connection = connect(db_path)
    try:
        with transaction(connection):
            connection.execute(
                """
                INSERT INTO emergency_cases (
                    case_id, input_type, status, created_at, updated_at
                )
                VALUES (?, 'text', 'received', ?, ?)
                """,
                (case_id, TIMESTAMP, TIMESTAMP),
            )
    finally:
        connection.close()


def _event(
    *,
    case_id: str | None = "case-001",
    event_type: str = "case_received",
    actor: str = "system",
    payload: dict[str, object] | None = None,
    correlation_id: str | None = None,
    created_at: datetime | None = None,
    audit_id: str | None = None,
    seq: int | None = None,
) -> AuditEvent:
    return AuditEvent(
        audit_id=audit_id,
        case_id=case_id,
        seq=seq,
        event_type=event_type,
        actor=actor,
        payload=payload or {},
        correlation_id=correlation_id,
        created_at=created_at,
    )


def test_append_assigns_ordered_ids_and_round_trips_events(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path)
    repository = SQLiteAuditRepository(db_path)
    created_at = datetime(2026, 12, 24, 12, 30, tzinfo=timezone.utc)

    first_id = repository.append(
        _event(
            event_type="case_received",
            actor="operator:op-demo",
            payload={"input_type": "text", "note": "synthetic", "bangla": "বাংলা"},
            correlation_id="corr-001",
            created_at=created_at,
        )
    )
    second_id = repository.append(
        _event(event_type="fields_extracted", actor="agent", seq=99)
    )

    assert first_id != second_id
    events = repository.list_for_case("case-001")
    assert [event.seq for event in events] == [1, 2]
    assert [event.audit_id for event in events] == [first_id, second_id]
    assert events[0].event_type == "case_received"
    assert events[0].actor == "operator:op-demo"
    assert events[0].payload == {
        "input_type": "text",
        "note": "synthetic",
        "bangla": "বাংলা",
    }
    assert events[0].correlation_id == "corr-001"
    assert events[0].created_at == created_at
    assert events[1].seq == 2
    assert events[1].event_type == "fields_extracted"


def test_sequences_are_independent_per_case(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path, "case-001")
    _insert_case(db_path, "case-002")
    repository = SQLiteAuditRepository(db_path)

    for case_id in ("case-001", "case-001", "case-002"):
        repository.append(_event(case_id=case_id))

    assert [event.seq for event in repository.list_for_case("case-001")] == [1, 2]
    assert [event.seq for event in repository.list_for_case("case-002")] == [1]


def test_system_events_without_case_are_supported(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    repository = SQLiteAuditRepository(db_path)

    repository.append(_event(case_id=None, event_type="system_started"))
    repository.append(_event(case_id=None, event_type="system_ready"))

    events = repository.list_events(case_id=None)
    system_events = [event for event in events if event.case_id is None]
    assert [event.seq for event in system_events] == [1, 2]
    assert [event.event_type for event in system_events] == [
        "system_started",
        "system_ready",
    ]


def test_list_events_filters_and_bounds_limit(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path, "case-001")
    _insert_case(db_path, "case-002")
    repository = SQLiteAuditRepository(db_path)
    repository.append(_event(case_id="case-001", event_type="case_received"))
    repository.append(_event(case_id="case-001", event_type="fields_extracted"))
    repository.append(_event(case_id="case-002", event_type="case_received"))

    case_events = repository.list_events(case_id="case-001")
    assert [(event.case_id, event.seq) for event in case_events] == [
        ("case-001", 1),
        ("case-001", 2),
    ]

    received = repository.list_events(event_type="case_received")
    assert len(received) == 2
    assert all(event.event_type == "case_received" for event in received)

    limited = repository.list_events(limit=1)
    assert len(limited) == 1

    with pytest.raises(TriageValidationError):
        repository.list_events(limit=0)
    with pytest.raises(TriageValidationError):
        repository.list_events(limit=501)


def test_unknown_case_raises_not_found_without_consuming_sequence(
    tmp_path: Path,
) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path)
    repository = SQLiteAuditRepository(db_path)

    with pytest.raises(NotFoundError):
        repository.append(_event(case_id="missing-case"))

    repository.append(_event(case_id="case-001"))
    assert [event.seq for event in repository.list_for_case("case-001")] == [1]


def test_duplicate_audit_id_is_rejected_and_rolled_back(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path)
    repository = SQLiteAuditRepository(db_path)
    repository.append(_event(audit_id="audit-fixed"))

    with pytest.raises(ConflictError):
        repository.append(_event(audit_id="audit-fixed", event_type="fields_extracted"))

    events = repository.list_for_case("case-001")
    assert len(events) == 1
    assert events[0].seq == 1


def test_append_audit_event_requires_active_transaction(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path)
    connection = connect(db_path)
    try:
        with pytest.raises(RuntimeError, match="active transaction"):
            append_audit_event(connection, _event(case_id="case-001"))
    finally:
        connection.close()


def test_explicit_audit_id_and_created_at_are_preserved(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path)
    repository = SQLiteAuditRepository(db_path)
    created_at = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)

    audit_id = repository.append(
        _event(
            audit_id="audit-explicit",
            created_at=created_at,
            event_type="case_received",
        )
    )

    assert audit_id == "audit-explicit"
    events = repository.list_for_case("case-001")
    assert len(events) == 1
    assert events[0].audit_id == "audit-explicit"
    assert events[0].created_at == created_at


def test_concurrent_appends_produce_unique_ordered_sequences(tmp_path: Path) -> None:
    db_path = _init_database(tmp_path)
    _insert_case(db_path)
    repository = SQLiteAuditRepository(db_path)
    worker_count = 4
    events_per_worker = 5
    total_events = worker_count * events_per_worker

    def append_one(index: int) -> str:
        return repository.append(
            _event(
                event_type="fields_extracted",
                actor=f"worker:{index}",
                payload={"index": index},
            )
        )

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        audit_ids = list(executor.map(append_one, range(total_events)))

    assert len(set(audit_ids)) == total_events
    stored = repository.list_for_case("case-001")
    assert len(stored) == total_events
    assert [event.seq for event in stored] == list(range(1, total_events + 1))
    assert {event.audit_id for event in stored} == set(audit_ids)
    assert {event.actor for event in stored} == {
        f"worker:{index}" for index in range(total_events)
    }
