"""Append-only SQLite audit log repository with per-case ordering."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4

from triage.core.exceptions import (
    ConflictError,
    NotFoundError,
    TriageValidationError,
)
from triage.core.models import AuditEvent
from triage.storage.db import (
    connect,
    format_utc_timestamp,
    transaction,
    utc_now,
)

_EVENT_COLUMNS = (
    "audit_id, case_id, seq, event_type, actor, payload_json, "
    "correlation_id, created_at"
)
_MAX_LIST_LIMIT = 500


def _row_to_audit_event(row: sqlite3.Row) -> AuditEvent:
    raw_payload = row["payload_json"]
    loaded: Any = json.loads(raw_payload) if isinstance(raw_payload, str) else {}
    if not isinstance(loaded, dict):
        raise TriageValidationError("Stored audit payload must be a JSON object")
    payload: dict[str, Any] = {str(key): value for key, value in loaded.items()}
    return AuditEvent(
        audit_id=row["audit_id"],
        case_id=row["case_id"],
        seq=row["seq"],
        event_type=row["event_type"],
        actor=row["actor"],
        payload=payload,
        correlation_id=row["correlation_id"],
        created_at=row["created_at"],
    )


def _next_sequence(connection: sqlite3.Connection, case_id: str | None) -> int:
    if case_id is None:
        row = connection.execute(
            "SELECT COALESCE(MAX(seq), 0) + 1 AS next_seq "
            "FROM audit_logs WHERE case_id IS NULL"
        ).fetchone()
    else:
        row = connection.execute(
            "SELECT COALESCE(MAX(seq), 0) + 1 AS next_seq "
            "FROM audit_logs WHERE case_id = ?",
            (case_id,),
        ).fetchone()
    if row is None:
        return 1
    return int(row["next_seq"])


def append_audit_event(connection: sqlite3.Connection, event: AuditEvent) -> AuditEvent:
    """Insert an audit event inside an active write transaction.

    The next per-case sequence number is computed under ``BEGIN IMMEDIATE`` so
    concurrent writers cannot receive the same sequence. The repository ignores
    any caller-provided ``seq`` and always assigns the next number.
    """
    if not connection.in_transaction:
        raise RuntimeError("append_audit_event requires an active transaction")
    if event.case_id is not None:
        case_row = connection.execute(
            "SELECT 1 FROM emergency_cases WHERE case_id = ?", (event.case_id,)
        ).fetchone()
        if case_row is None:
            raise NotFoundError(f"Case '{event.case_id}' not found")

    audit_id = event.audit_id or str(uuid4())
    sequence = _next_sequence(connection, event.case_id)
    created_at = event.created_at or utc_now()
    payload_json = json.dumps(
        event.payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    try:
        connection.execute(
            """
            INSERT INTO audit_logs (
                audit_id, case_id, seq, event_type, actor, payload_json,
                correlation_id, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                audit_id,
                event.case_id,
                sequence,
                event.event_type,
                event.actor,
                payload_json,
                event.correlation_id,
                format_utc_timestamp(created_at),
            ),
        )
    except sqlite3.IntegrityError as exc:
        raise ConflictError("Audit event conflicts with existing data") from exc

    return event.model_copy(
        update={
            "audit_id": audit_id,
            "seq": sequence,
            "created_at": created_at,
        }
    )


class SQLiteAuditRepository:
    """Persist and query ordered audit events in SQLite."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def append(self, event: AuditEvent) -> str:
        """Append an event atomically and return the assigned audit ID."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                stored = append_audit_event(connection, event)
        finally:
            connection.close()
        if stored.audit_id is None:
            raise RuntimeError("Stored audit event is missing audit_id")
        return stored.audit_id

    def list_for_case(self, case_id: str) -> list[AuditEvent]:
        """Return all events for a case in ascending sequence order."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                f"SELECT {_EVENT_COLUMNS} FROM audit_logs "
                "WHERE case_id = ? ORDER BY seq ASC",
                (case_id,),
            ).fetchall()
            return [_row_to_audit_event(row) for row in rows]
        finally:
            connection.close()

    def list_events(
        self,
        *,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Return bounded audit events, optionally filtered by case or type."""
        if limit < 1 or limit > _MAX_LIST_LIMIT:
            raise TriageValidationError(
                f"limit must be between 1 and {_MAX_LIST_LIMIT}"
            )
        clauses: list[str] = []
        parameters: list[object] = []
        if case_id is not None:
            clauses.append("case_id = ?")
            parameters.append(case_id)
        if event_type is not None:
            clauses.append("event_type = ?")
            parameters.append(event_type)
        where_clause = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        order_clause = (
            "seq ASC" if case_id is not None else "created_at ASC, audit_id ASC"
        )
        parameters.append(limit)
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                f"SELECT {_EVENT_COLUMNS} FROM audit_logs{where_clause} "
                f"ORDER BY {order_clause} LIMIT ?",
                parameters,
            ).fetchall()
            return [_row_to_audit_event(row) for row in rows]
        finally:
            connection.close()


__all__ = ["SQLiteAuditRepository", "append_audit_event"]
