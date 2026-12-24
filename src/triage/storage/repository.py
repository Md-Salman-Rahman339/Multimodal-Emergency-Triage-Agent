"""SQLite repositories for cases, resources, routes, recommendations and protocols."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import ValidationError as PydanticValidationError

from triage.core.enums import (
    Algorithm,
    AmbulanceStatus,
    CaseStatus,
    ExtractionMethod,
    RecommendationStatus,
    ReviewDecision,
)
from triage.core.exceptions import (
    ConflictError,
    InternalError,
    NotFoundError,
    TriageValidationError,
)
from triage.core.models import (
    AmbulanceInfo,
    AuditEvent,
    CaseRecord,
    HospitalInfo,
    PatientFields,
    Recommendation,
    ReviewDecisionModel,
    RouteResult,
)
from triage.storage.audit import append_audit_event
from triage.storage.db import (
    connect,
    format_utc_timestamp,
    transaction,
    utc_now,
)

_TERMINAL_CASE_STATUSES = frozenset(
    {CaseStatus.APPROVED, CaseStatus.REJECTED, CaseStatus.FAILED}
)
_REVIEW_ONLY_CASE_STATUSES = frozenset({CaseStatus.APPROVED, CaseStatus.REJECTED})
_NON_REVIEW_TRANSITIONS: dict[CaseStatus, frozenset[CaseStatus]] = {
    CaseStatus.RECEIVED: frozenset({CaseStatus.PROCESSING, CaseStatus.FAILED}),
    CaseStatus.PROCESSING: frozenset({CaseStatus.PENDING_REVIEW, CaseStatus.FAILED}),
    CaseStatus.PENDING_REVIEW: frozenset(),
    CaseStatus.APPROVED: frozenset(),
    CaseStatus.REJECTED: frozenset(),
    CaseStatus.FAILED: frozenset(),
}
_MAX_RECENT_CASES = 100

_RECENT_CASE_LIMIT_ERROR = f"limit must be between 1 and {_MAX_RECENT_CASES}"


@dataclass(frozen=True)
class StoredRoute:
    """Persisted route row with its deterministic computation metadata."""

    route_id: str
    case_id: str
    algorithm: Algorithm
    origin_node_id: str
    destination_node_id: str
    result: RouteResult
    ambulance_id: str | None = None


@dataclass(frozen=True)
class RecommendationHospitalRecord:
    """Persisted ranked/eligible hospital entry for a recommendation."""

    recommendation_id: str
    hospital_id: str
    rank: int
    estimated_cost_min: float | None
    eligible: bool
    reason: str | None = None


@dataclass(frozen=True)
class RecommendationSourceRecord:
    """Persisted citation linking a recommendation to a protocol chunk."""

    recommendation_id: str
    chunk_id: str
    similarity_score: float
    rank: int
    cited_text: str | None = None


@dataclass(frozen=True)
class ProtocolDocumentRecord:
    """Persisted protocol document metadata."""

    doc_id: str
    title: str
    source_name: str
    source_url: str | None
    approval_status: str
    checksum: str
    added_at: datetime
    notes: str | None = None


@dataclass(frozen=True)
class ProtocolChunkRecord:
    """Persisted protocol chunk metadata linked to SQLite metadata storage."""

    chunk_id: str
    doc_id: str
    chunk_index: int
    text: str
    token_count: int
    metadata: dict[str, Any] = field(default_factory=dict)


def _dump_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _load_json_list(raw: object) -> list[str]:
    loaded: Any = json.loads(str(raw))
    if not isinstance(loaded, list):
        raise TriageValidationError("Stored JSON field must be an array")
    return [str(item) for item in loaded]


def _load_json_dict(raw: object) -> dict[str, Any]:
    loaded: Any = json.loads(str(raw))
    if not isinstance(loaded, dict):
        raise TriageValidationError("Stored JSON field must be an object")
    return {str(key): value for key, value in loaded.items()}


def _parse_stored_datetime(raw: object) -> datetime:
    text = str(raw)
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return parsed


def _row_to_patient_fields(row: sqlite3.Row) -> PatientFields:
    data: dict[str, Any] = {
        "location_text": row["location_text"],
        "location_node_id": row["location_node_id"],
        "reported_symptoms": _load_json_list(row["symptoms_json"]),
        "age_years": row["age_years"],
        "consciousness": row["consciousness"],
        "breathing": row["breathing"],
        "missing_fields": _load_json_list(row["missing_fields_json"]),
        "extraction_method": row["extraction_method"],
        "confidence": row["confidence"],
    }
    return PatientFields.model_validate(data)


def _write_patient_fields(
    connection: sqlite3.Connection,
    case_id: str,
    fields: PatientFields,
    updated_at: str,
) -> None:
    connection.execute(
        """
        INSERT INTO patient_information (
            case_id, location_text, location_node_id, symptoms_json, age_years,
            consciousness, breathing, missing_fields_json, extraction_method,
            confidence, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(case_id) DO UPDATE SET
            location_text = excluded.location_text,
            location_node_id = excluded.location_node_id,
            symptoms_json = excluded.symptoms_json,
            age_years = excluded.age_years,
            consciousness = excluded.consciousness,
            breathing = excluded.breathing,
            missing_fields_json = excluded.missing_fields_json,
            extraction_method = excluded.extraction_method,
            confidence = excluded.confidence,
            updated_at = excluded.updated_at
        """,
        (
            case_id,
            fields.location_text,
            fields.location_node_id,
            _dump_json(fields.reported_symptoms),
            fields.age_years,
            fields.consciousness.value,
            fields.breathing.value,
            _dump_json(fields.missing_fields),
            fields.extraction_method.value,
            fields.confidence,
            updated_at,
        ),
    )


def _row_to_case_record(
    case_row: sqlite3.Row, patient_row: sqlite3.Row | None
) -> CaseRecord:
    raw_metadata = case_row["asr_metadata_json"]
    metadata = _load_json_dict(raw_metadata) if raw_metadata is not None else None
    data: dict[str, Any] = {
        "case_id": case_row["case_id"],
        "input_type": case_row["input_type"],
        "status": case_row["status"],
        "raw_text": case_row["raw_text"],
        "audio_ref": case_row["audio_ref"],
        "transcript": case_row["transcript"],
        "transcript_edited": case_row["transcript_edited"],
        "patient_fields": (
            _row_to_patient_fields(patient_row) if patient_row is not None else None
        ),
        "asr_metadata": metadata,
        "created_at": case_row["created_at"],
        "updated_at": case_row["updated_at"],
    }
    return CaseRecord.model_validate(data)


def _require_editable_case(connection: sqlite3.Connection, case_id: str) -> CaseStatus:
    row = connection.execute(
        "SELECT status FROM emergency_cases WHERE case_id = ?", (case_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError(f"Case '{case_id}' not found")
    status = CaseStatus(row["status"])
    if status in _TERMINAL_CASE_STATUSES:
        raise ConflictError(
            f"Case '{case_id}' is {status.value} and cannot be modified"
        )
    return status


class SQLiteCaseRepository:
    """CRUD operations for emergency cases and patient fields."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def create(self, case: CaseRecord) -> CaseRecord:
        """Create a case and any supplied patient fields in one transaction."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.execute(
                        """
                        INSERT INTO emergency_cases (
                            case_id, input_type, status, raw_text, audio_ref,
                            transcript, transcript_edited, asr_metadata_json,
                            created_at, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            case.case_id,
                            case.input_type.value,
                            case.status.value,
                            case.raw_text,
                            case.audio_ref,
                            case.transcript,
                            case.transcript_edited,
                            (
                                _dump_json(case.asr_metadata)
                                if case.asr_metadata is not None
                                else None
                            ),
                            format_utc_timestamp(case.created_at),
                            format_utc_timestamp(case.updated_at),
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise ConflictError(
                        f"Case '{case.case_id}' already exists"
                    ) from exc
                if case.patient_fields is not None:
                    try:
                        _write_patient_fields(
                            connection,
                            case.case_id,
                            case.patient_fields,
                            format_utc_timestamp(case.updated_at),
                        )
                    except sqlite3.IntegrityError as exc:
                        raise TriageValidationError(
                            "Patient information references an unknown location node"
                        ) from exc
        finally:
            connection.close()
        stored = self.get(case.case_id)
        if stored is None:
            raise InternalError("Created case could not be read back")
        return stored

    def get(self, case_id: str) -> CaseRecord | None:
        """Return a full case record or None when the case does not exist."""
        connection = connect(self._db_path)
        try:
            case_row = connection.execute(
                "SELECT * FROM emergency_cases WHERE case_id = ?", (case_id,)
            ).fetchone()
            if case_row is None:
                return None
            patient_row = connection.execute(
                "SELECT * FROM patient_information WHERE case_id = ?", (case_id,)
            ).fetchone()
            return _row_to_case_record(case_row, patient_row)
        finally:
            connection.close()

    def save_fields(
        self,
        case_id: str,
        fields: PatientFields,
        method: ExtractionMethod | None = None,
    ) -> None:
        """Upsert patient fields for an editable case and bump timestamps."""
        if method is not None:
            try:
                normalized_method = ExtractionMethod(method)
            except ValueError as exc:
                raise TriageValidationError(
                    f"Invalid extraction method: {method!r}"
                ) from exc
            fields = fields.model_copy(update={"extraction_method": normalized_method})
        timestamp = format_utc_timestamp(utc_now())
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                _require_editable_case(connection, case_id)
                try:
                    _write_patient_fields(connection, case_id, fields, timestamp)
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Patient information references an unknown location node"
                    ) from exc
                connection.execute(
                    "UPDATE emergency_cases SET updated_at = ? WHERE case_id = ?",
                    (timestamp, case_id),
                )
        finally:
            connection.close()

    def save_transcript(
        self,
        case_id: str,
        transcript: str,
        asr_metadata: dict[str, Any] | None = None,
    ) -> None:
        """Store ASR transcript output and optional metadata for a case."""
        timestamp = format_utc_timestamp(utc_now())
        metadata_json = _dump_json(asr_metadata) if asr_metadata is not None else None
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                _require_editable_case(connection, case_id)
                connection.execute(
                    """
                    UPDATE emergency_cases
                    SET transcript = ?, asr_metadata_json = ?, updated_at = ?
                    WHERE case_id = ?
                    """,
                    (transcript, metadata_json, timestamp, case_id),
                )
        finally:
            connection.close()

    def update_transcript(self, case_id: str, transcript_edited: str) -> None:
        """Store an operator-corrected transcript for an editable case."""
        if not isinstance(transcript_edited, str) or not transcript_edited.strip():
            raise TriageValidationError("transcript_edited must not be empty")
        timestamp = format_utc_timestamp(utc_now())
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                _require_editable_case(connection, case_id)
                connection.execute(
                    """
                    UPDATE emergency_cases
                    SET transcript_edited = ?, updated_at = ?
                    WHERE case_id = ?
                    """,
                    (transcript_edited, timestamp, case_id),
                )
        finally:
            connection.close()

    def set_status(self, case_id: str, status: CaseStatus) -> None:
        """Apply an allowed non-review status transition."""
        try:
            target = CaseStatus(status)
        except ValueError as exc:
            raise TriageValidationError(f"Invalid case status: {status!r}") from exc
        timestamp = format_utc_timestamp(utc_now())
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                row = connection.execute(
                    "SELECT status FROM emergency_cases WHERE case_id = ?",
                    (case_id,),
                ).fetchone()
                if row is None:
                    raise NotFoundError(f"Case '{case_id}' not found")
                current = CaseStatus(row["status"])
                if target in _REVIEW_ONLY_CASE_STATUSES:
                    raise ConflictError(
                        "Review decisions must be recorded through the review workflow"
                    )
                if target not in _NON_REVIEW_TRANSITIONS[current]:
                    raise ConflictError(
                        f"Invalid case status transition: "
                        f"{current.value} -> {target.value}"
                    )
                connection.execute(
                    """
                    UPDATE emergency_cases
                    SET status = ?, updated_at = ?
                    WHERE case_id = ?
                    """,
                    (target.value, timestamp, case_id),
                )
        finally:
            connection.close()

    def list_recent(self, limit: int = 20) -> list[CaseRecord]:
        """List recent cases by creation time with full patient fields."""
        if limit < 1 or limit > _MAX_RECENT_CASES:
            raise TriageValidationError(_RECENT_CASE_LIMIT_ERROR)
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                """
                SELECT * FROM emergency_cases
                ORDER BY created_at DESC, case_id ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            cases: list[CaseRecord] = []
            for row in rows:
                patient_row = connection.execute(
                    "SELECT * FROM patient_information WHERE case_id = ?",
                    (row["case_id"],),
                ).fetchone()
                cases.append(_row_to_case_record(row, patient_row))
            return cases
        finally:
            connection.close()


def _row_to_ambulance(row: sqlite3.Row) -> AmbulanceInfo:
    return AmbulanceInfo(
        ambulance_id=row["ambulance_id"],
        call_sign=row["call_sign"],
        status=row["status"],
        node_id=row["node_id"],
        vehicle_type=row["vehicle_type"],
        crew_count=row["crew_count"],
        speed_kmph=row["speed_kmph"],
        equipment=_load_json_list(row["equipment_json"]),
        fuel_pct=row["fuel_pct"],
    )


class SQLiteAmbulanceRepository:
    """Read and upsert simulated ambulance resources."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def list(self, status: AmbulanceStatus | None = None) -> list[AmbulanceInfo]:
        """List ambulances, optionally filtered by validated status."""
        parameters: list[object] = []
        where_clause = ""
        if status is not None:
            try:
                normalized = AmbulanceStatus(status)
            except ValueError as exc:
                raise TriageValidationError(
                    f"Invalid ambulance status: {status!r}"
                ) from exc
            where_clause = " WHERE status = ?"
            parameters.append(normalized.value)
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                f"SELECT * FROM ambulances{where_clause} ORDER BY ambulance_id ASC",
                parameters,
            ).fetchall()
            return [_row_to_ambulance(row) for row in rows]
        finally:
            connection.close()

    def get(self, ambulance_id: str) -> AmbulanceInfo | None:
        """Return a single ambulance or None when it does not exist."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM ambulances WHERE ambulance_id = ?", (ambulance_id,)
            ).fetchone()
            return _row_to_ambulance(row) if row is not None else None
        finally:
            connection.close()

    def upsert(self, ambulance: AmbulanceInfo) -> AmbulanceInfo:
        """Insert or update an ambulance record."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.execute(
                        """
                        INSERT INTO ambulances (
                            ambulance_id, call_sign, status, node_id,
                            vehicle_type, crew_count, speed_kmph,
                            equipment_json, fuel_pct
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(ambulance_id) DO UPDATE SET
                            call_sign = excluded.call_sign,
                            status = excluded.status,
                            node_id = excluded.node_id,
                            vehicle_type = excluded.vehicle_type,
                            crew_count = excluded.crew_count,
                            speed_kmph = excluded.speed_kmph,
                            equipment_json = excluded.equipment_json,
                            fuel_pct = excluded.fuel_pct
                        """,
                        (
                            ambulance.ambulance_id,
                            ambulance.call_sign,
                            ambulance.status.value,
                            ambulance.node_id,
                            ambulance.vehicle_type.value,
                            ambulance.crew_count,
                            ambulance.speed_kmph,
                            _dump_json(ambulance.equipment),
                            ambulance.fuel_pct,
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise ConflictError(
                        "Ambulance conflicts with existing data or an unknown node"
                    ) from exc
        finally:
            connection.close()
        stored = self.get(ambulance.ambulance_id)
        if stored is None:
            raise InternalError("Upserted ambulance could not be read back")
        return stored


def _row_to_hospital(row: sqlite3.Row, facilities: dict[str, bool]) -> HospitalInfo:
    return HospitalInfo(
        hospital_id=row["hospital_id"],
        name=row["name"],
        node_id=row["node_id"],
        ed_active=bool(row["ed_active"]),
        capacity=row["capacity"],
        ed_beds_free=row["ed_beds_free"],
        status=row["status"],
        facilities=facilities,
        latitude=row["latitude"],
        longitude=row["longitude"],
        notes=row["notes"],
    )


class SQLiteHospitalRepository:
    """Read and upsert simulated hospitals with their facility map."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def _facility_map(
        self, connection: sqlite3.Connection, hospital_id: str
    ) -> dict[str, bool]:
        rows = connection.execute(
            """
            SELECT facility_name, available FROM hospital_facilities
            WHERE hospital_id = ? ORDER BY facility_name ASC
            """,
            (hospital_id,),
        ).fetchall()
        return {str(row["facility_name"]): bool(row["available"]) for row in rows}

    def list(self) -> list[HospitalInfo]:
        """List hospitals ordered by ID with nested facility availability."""
        connection = connect(self._db_path)
        try:
            hospital_rows = connection.execute(
                "SELECT * FROM hospitals ORDER BY hospital_id ASC"
            ).fetchall()
            facility_rows = connection.execute(
                """
                SELECT hospital_id, facility_name, available
                FROM hospital_facilities
                ORDER BY hospital_id ASC, facility_name ASC
                """
            ).fetchall()
            grouped: dict[str, dict[str, bool]] = {}
            for row in facility_rows:
                grouped.setdefault(str(row["hospital_id"]), {})[
                    str(row["facility_name"])
                ] = bool(row["available"])
            return [
                _row_to_hospital(row, grouped.get(str(row["hospital_id"]), {}))
                for row in hospital_rows
            ]
        finally:
            connection.close()

    def get(self, hospital_id: str) -> HospitalInfo | None:
        """Return one hospital with facilities or None when absent."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM hospitals WHERE hospital_id = ?", (hospital_id,)
            ).fetchone()
            if row is None:
                return None
            return _row_to_hospital(row, self._facility_map(connection, hospital_id))
        finally:
            connection.close()

    def upsert(self, hospital: HospitalInfo) -> HospitalInfo:
        """Insert or update a hospital and replace its facility rows."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.execute(
                        """
                        INSERT INTO hospitals (
                            hospital_id, name, node_id, ed_active, capacity,
                            ed_beds_free, status, latitude, longitude, notes
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(hospital_id) DO UPDATE SET
                            name = excluded.name,
                            node_id = excluded.node_id,
                            ed_active = excluded.ed_active,
                            capacity = excluded.capacity,
                            ed_beds_free = excluded.ed_beds_free,
                            status = excluded.status,
                            latitude = excluded.latitude,
                            longitude = excluded.longitude,
                            notes = excluded.notes
                        """,
                        (
                            hospital.hospital_id,
                            hospital.name,
                            hospital.node_id,
                            int(hospital.ed_active),
                            hospital.capacity,
                            hospital.ed_beds_free,
                            hospital.status.value,
                            hospital.latitude,
                            hospital.longitude,
                            hospital.notes,
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise ConflictError(
                        "Hospital conflicts with existing data or an unknown node"
                    ) from exc
                connection.execute(
                    "DELETE FROM hospital_facilities WHERE hospital_id = ?",
                    (hospital.hospital_id,),
                )
                if hospital.facilities:
                    connection.executemany(
                        """
                        INSERT INTO hospital_facilities (
                            hospital_id, facility_name, available
                        )
                        VALUES (?, ?, ?)
                        """,
                        [
                            (hospital.hospital_id, name, int(available))
                            for name, available in sorted(hospital.facilities.items())
                        ],
                    )
        finally:
            connection.close()
        stored = self.get(hospital.hospital_id)
        if stored is None:
            raise InternalError("Upserted hospital could not be read back")
        return stored


def _row_to_route_result(row: sqlite3.Row) -> RouteResult:
    return RouteResult(
        found=bool(row["found"]),
        path_node_ids=_load_json_list(row["path_nodes_json"]),
        cost_min=row["cost_min"],
        distance_km=row["distance_km"],
        explored_nodes=row["explored_nodes"],
        runtime_ms=row["runtime_ms"],
    )


def _row_to_stored_route(row: sqlite3.Row) -> StoredRoute:
    return StoredRoute(
        route_id=row["route_id"],
        case_id=row["case_id"],
        algorithm=Algorithm(row["algorithm"]),
        origin_node_id=row["origin_node_id"],
        destination_node_id=row["destination_node_id"],
        result=_row_to_route_result(row),
        ambulance_id=row["ambulance_id"],
    )


class SQLiteRouteRepository:
    """Persist and query deterministic route results."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def save(
        self,
        *,
        case_id: str,
        algorithm: Algorithm,
        origin_node_id: str,
        destination_node_id: str,
        result: RouteResult,
        ambulance_id: str | None = None,
        route_id: str | None = None,
    ) -> StoredRoute:
        """Persist one route result and return its stored record."""
        try:
            normalized_algorithm = Algorithm(algorithm)
        except ValueError as exc:
            raise TriageValidationError(
                f"Invalid routing algorithm: {algorithm!r}"
            ) from exc
        new_route_id = route_id or str(uuid4())
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                case_row = connection.execute(
                    "SELECT 1 FROM emergency_cases WHERE case_id = ?", (case_id,)
                ).fetchone()
                if case_row is None:
                    raise NotFoundError(f"Case '{case_id}' not found")
                try:
                    connection.execute(
                        """
                        INSERT INTO routes (
                            route_id, case_id, algorithm, origin_node_id,
                            destination_node_id, path_nodes_json, cost_min,
                            distance_km, explored_nodes, runtime_ms,
                            ambulance_id, found
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            new_route_id,
                            case_id,
                            normalized_algorithm.value,
                            origin_node_id,
                            destination_node_id,
                            _dump_json(result.path_node_ids),
                            result.cost_min,
                            result.distance_km,
                            result.explored_nodes,
                            result.runtime_ms,
                            ambulance_id,
                            int(result.found),
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Route violates a database constraint"
                    ) from exc
        finally:
            connection.close()
        return StoredRoute(
            route_id=new_route_id,
            case_id=case_id,
            algorithm=normalized_algorithm,
            origin_node_id=origin_node_id,
            destination_node_id=destination_node_id,
            result=result,
            ambulance_id=ambulance_id,
        )

    def get(self, route_id: str) -> StoredRoute | None:
        """Return one stored route or None when absent."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM routes WHERE route_id = ?", (route_id,)
            ).fetchone()
            return _row_to_stored_route(row) if row is not None else None
        finally:
            connection.close()

    def list_for_case(self, case_id: str) -> list[StoredRoute]:
        """Return stored routes for a case in insertion order."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                "SELECT * FROM routes WHERE case_id = ? ORDER BY rowid ASC",
                (case_id,),
            ).fetchall()
            return [_row_to_stored_route(row) for row in rows]
        finally:
            connection.close()


def _row_to_recommendation(row: sqlite3.Row) -> Recommendation:
    raw_model_info = row["model_info_json"]
    model_info = _load_json_dict(raw_model_info) if raw_model_info is not None else None
    data: dict[str, Any] = {
        "recommendation_id": row["recommendation_id"],
        "case_id": row["case_id"],
        "status": row["status"],
        "summary": row["summary"],
        "selected_ambulance_id": row["selected_ambulance_id"],
        "selected_hospital_id": row["selected_hospital_id"],
        "reasons": _load_json_list(row["reasons_json"]),
        "flags": _load_json_list(row["flags_json"]),
        "model_info": model_info,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    return Recommendation.model_validate(data)


class SQLiteRecommendationRepository:
    """Persist recommendation records, hospital rankings and citations."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def save(self, recommendation: Recommendation) -> Recommendation:
        """Insert or update a persisted recommendation record."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                case_row = connection.execute(
                    "SELECT 1 FROM emergency_cases WHERE case_id = ?",
                    (recommendation.case_id,),
                ).fetchone()
                if case_row is None:
                    raise NotFoundError(f"Case '{recommendation.case_id}' not found")
                try:
                    connection.execute(
                        """
                        INSERT INTO recommendations (
                            recommendation_id, case_id, status, summary,
                            selected_ambulance_id, selected_hospital_id,
                            reasons_json, flags_json, model_info_json,
                            created_at, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(recommendation_id) DO UPDATE SET
                            status = excluded.status,
                            summary = excluded.summary,
                            selected_ambulance_id = excluded.selected_ambulance_id,
                            selected_hospital_id = excluded.selected_hospital_id,
                            reasons_json = excluded.reasons_json,
                            flags_json = excluded.flags_json,
                            model_info_json = excluded.model_info_json,
                            updated_at = excluded.updated_at
                        """,
                        (
                            recommendation.recommendation_id,
                            recommendation.case_id,
                            recommendation.status.value,
                            recommendation.summary,
                            recommendation.selected_ambulance_id,
                            recommendation.selected_hospital_id,
                            _dump_json(recommendation.reasons),
                            _dump_json(recommendation.flags),
                            (
                                _dump_json(recommendation.model_info)
                                if recommendation.model_info is not None
                                else None
                            ),
                            format_utc_timestamp(recommendation.created_at),
                            format_utc_timestamp(recommendation.updated_at),
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Recommendation references an unknown resource"
                    ) from exc
        finally:
            connection.close()
        stored = self.get(recommendation.recommendation_id)
        if stored is None:
            raise InternalError("Saved recommendation could not be read back")
        return stored

    def get(self, recommendation_id: str) -> Recommendation | None:
        """Return one recommendation or None when absent."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM recommendations WHERE recommendation_id = ?",
                (recommendation_id,),
            ).fetchone()
            return _row_to_recommendation(row) if row is not None else None
        finally:
            connection.close()

    def list_for_case(self, case_id: str) -> list[Recommendation]:
        """Return recommendations for a case newest-first."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                """
                SELECT * FROM recommendations
                WHERE case_id = ?
                ORDER BY created_at DESC, recommendation_id DESC
                """,
                (case_id,),
            ).fetchall()
            return [_row_to_recommendation(row) for row in rows]
        finally:
            connection.close()

    def get_latest_for_case(self, case_id: str) -> Recommendation | None:
        """Return the newest recommendation for a case, if any."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                """
                SELECT * FROM recommendations
                WHERE case_id = ?
                ORDER BY created_at DESC, recommendation_id DESC
                LIMIT 1
                """,
                (case_id,),
            ).fetchone()
            return _row_to_recommendation(row) if row is not None else None
        finally:
            connection.close()

    def save_hospitals(self, entries: Sequence[RecommendationHospitalRecord]) -> None:
        """Upsert ranked/excluded hospital entries for recommendations."""
        if not entries:
            return
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.executemany(
                        """
                        INSERT INTO recommendation_hospitals (
                            recommendation_id, hospital_id, rank,
                            estimated_cost_min, eligible, reason
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(recommendation_id, hospital_id) DO UPDATE SET
                            rank = excluded.rank,
                            estimated_cost_min = excluded.estimated_cost_min,
                            eligible = excluded.eligible,
                            reason = excluded.reason
                        """,
                        [
                            (
                                entry.recommendation_id,
                                entry.hospital_id,
                                entry.rank,
                                entry.estimated_cost_min,
                                int(entry.eligible),
                                entry.reason,
                            )
                            for entry in entries
                        ],
                    )
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Recommendation hospital entry violates a constraint"
                    ) from exc
        finally:
            connection.close()

    def list_hospitals(
        self, recommendation_id: str
    ) -> list[RecommendationHospitalRecord]:
        """Return hospital entries for a recommendation ordered by rank."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                """
                SELECT * FROM recommendation_hospitals
                WHERE recommendation_id = ?
                ORDER BY rank ASC, hospital_id ASC
                """,
                (recommendation_id,),
            ).fetchall()
            return [
                RecommendationHospitalRecord(
                    recommendation_id=row["recommendation_id"],
                    hospital_id=row["hospital_id"],
                    rank=row["rank"],
                    estimated_cost_min=row["estimated_cost_min"],
                    eligible=bool(row["eligible"]),
                    reason=row["reason"],
                )
                for row in rows
            ]
        finally:
            connection.close()

    def save_sources(self, entries: Sequence[RecommendationSourceRecord]) -> None:
        """Upsert citation rows linking recommendations to protocol chunks."""
        if not entries:
            return
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.executemany(
                        """
                        INSERT INTO recommendation_sources (
                            recommendation_id, chunk_id, similarity_score,
                            rank, cited_text
                        )
                        VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(recommendation_id, chunk_id) DO UPDATE SET
                            similarity_score = excluded.similarity_score,
                            rank = excluded.rank,
                            cited_text = excluded.cited_text
                        """,
                        [
                            (
                                entry.recommendation_id,
                                entry.chunk_id,
                                entry.similarity_score,
                                entry.rank,
                                entry.cited_text,
                            )
                            for entry in entries
                        ],
                    )
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Recommendation source references an unknown record"
                    ) from exc
        finally:
            connection.close()

    def list_sources(self, recommendation_id: str) -> list[RecommendationSourceRecord]:
        """Return citation rows for a recommendation ordered by rank."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                """
                SELECT * FROM recommendation_sources
                WHERE recommendation_id = ?
                ORDER BY rank ASC, chunk_id ASC
                """,
                (recommendation_id,),
            ).fetchall()
            return [
                RecommendationSourceRecord(
                    recommendation_id=row["recommendation_id"],
                    chunk_id=row["chunk_id"],
                    similarity_score=row["similarity_score"],
                    rank=row["rank"],
                    cited_text=row["cited_text"],
                )
                for row in rows
            ]
        finally:
            connection.close()


def _row_to_protocol_document(row: sqlite3.Row) -> ProtocolDocumentRecord:
    return ProtocolDocumentRecord(
        doc_id=row["doc_id"],
        title=row["title"],
        source_name=row["source_name"],
        source_url=row["source_url"],
        approval_status=row["approval_status"],
        checksum=row["checksum"],
        added_at=_parse_stored_datetime(row["added_at"]),
        notes=row["notes"],
    )


def _row_to_protocol_chunk(row: sqlite3.Row) -> ProtocolChunkRecord:
    return ProtocolChunkRecord(
        chunk_id=row["chunk_id"],
        doc_id=row["doc_id"],
        chunk_index=row["chunk_index"],
        text=row["text"],
        token_count=row["token_count"],
        metadata=_load_json_dict(row["metadata_json"]),
    )


class SQLiteProtocolRepository:
    """Persist and query protocol document/chunk metadata."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def upsert_document(
        self, document: ProtocolDocumentRecord
    ) -> ProtocolDocumentRecord:
        """Insert or update protocol document metadata."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.execute(
                        """
                        INSERT INTO protocol_documents (
                            doc_id, title, source_name, source_url,
                            approval_status, checksum, added_at, notes
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(doc_id) DO UPDATE SET
                            title = excluded.title,
                            source_name = excluded.source_name,
                            source_url = excluded.source_url,
                            approval_status = excluded.approval_status,
                            checksum = excluded.checksum,
                            notes = excluded.notes
                        """,
                        (
                            document.doc_id,
                            document.title,
                            document.source_name,
                            document.source_url,
                            document.approval_status,
                            document.checksum,
                            format_utc_timestamp(document.added_at),
                            document.notes,
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Protocol document violates a database constraint"
                    ) from exc
        finally:
            connection.close()
        stored = self.get_document(document.doc_id)
        if stored is None:
            raise InternalError("Protocol document could not be read back")
        return stored

    def get_document(self, doc_id: str) -> ProtocolDocumentRecord | None:
        """Return protocol document metadata or None when absent."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM protocol_documents WHERE doc_id = ?", (doc_id,)
            ).fetchone()
            return _row_to_protocol_document(row) if row is not None else None
        finally:
            connection.close()

    def list_documents(self) -> list[ProtocolDocumentRecord]:
        """Return all protocol documents ordered by ID."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                "SELECT * FROM protocol_documents ORDER BY doc_id ASC"
            ).fetchall()
            return [_row_to_protocol_document(row) for row in rows]
        finally:
            connection.close()

    def upsert_chunk(self, chunk: ProtocolChunkRecord) -> ProtocolChunkRecord:
        """Insert or update protocol chunk metadata."""
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                try:
                    connection.execute(
                        """
                        INSERT INTO protocol_chunks (
                            chunk_id, doc_id, chunk_index, text,
                            token_count, metadata_json
                        )
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(chunk_id) DO UPDATE SET
                            doc_id = excluded.doc_id,
                            chunk_index = excluded.chunk_index,
                            text = excluded.text,
                            token_count = excluded.token_count,
                            metadata_json = excluded.metadata_json
                        """,
                        (
                            chunk.chunk_id,
                            chunk.doc_id,
                            chunk.chunk_index,
                            chunk.text,
                            chunk.token_count,
                            _dump_json(chunk.metadata),
                        ),
                    )
                except sqlite3.IntegrityError as exc:
                    raise TriageValidationError(
                        "Protocol chunk violates a database constraint"
                    ) from exc
        finally:
            connection.close()
        stored = self.get_chunk(chunk.chunk_id)
        if stored is None:
            raise InternalError("Protocol chunk could not be read back")
        return stored

    def get_chunk(self, chunk_id: str) -> ProtocolChunkRecord | None:
        """Return one protocol chunk or None when absent."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM protocol_chunks WHERE chunk_id = ?", (chunk_id,)
            ).fetchone()
            return _row_to_protocol_chunk(row) if row is not None else None
        finally:
            connection.close()

    def list_chunks(self, doc_id: str) -> list[ProtocolChunkRecord]:
        """Return chunks for a document ordered by chunk index."""
        connection = connect(self._db_path)
        try:
            rows = connection.execute(
                """
                SELECT * FROM protocol_chunks
                WHERE doc_id = ?
                ORDER BY chunk_index ASC
                """,
                (doc_id,),
            ).fetchall()
            return [_row_to_protocol_chunk(row) for row in rows]
        finally:
            connection.close()


class SQLiteReviewRepository:
    """Human review lookup and atomic approve/reject transactions."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = db_path

    def get_for_case(self, case_id: str) -> ReviewDecisionModel | None:
        """Return the human review for a case, if one exists."""
        connection = connect(self._db_path)
        try:
            row = connection.execute(
                "SELECT * FROM human_reviews WHERE case_id = ?", (case_id,)
            ).fetchone()
            if row is None:
                return None
            return ReviewDecisionModel(
                review_id=row["review_id"],
                case_id=row["case_id"],
                decision=row["decision"],
                reviewer=row["reviewer"],
                notes=row["notes"],
                decided_at=row["decided_at"],
            )
        finally:
            connection.close()

    def record_decision(
        self,
        case_id: str,
        decision: ReviewDecision,
        reviewer: str,
        notes: str | None = None,
        *,
        correlation_id: str | None = None,
    ) -> ReviewDecisionModel:
        """Atomically record approval/rejection, update state and append audit."""
        try:
            validated = ReviewDecisionModel(
                case_id=case_id,
                decision=decision,
                reviewer=reviewer,
                notes=notes,
            )
        except PydanticValidationError as exc:
            raise TriageValidationError("Invalid review decision data") from exc
        review_id = str(uuid4())
        decided_at = utc_now()
        timestamp = format_utc_timestamp(decided_at)
        connection = connect(self._db_path)
        try:
            with transaction(connection):
                case_row = connection.execute(
                    "SELECT status FROM emergency_cases WHERE case_id = ?",
                    (case_id,),
                ).fetchone()
                if case_row is None:
                    raise NotFoundError(f"Case '{case_id}' not found")
                current_status = CaseStatus(case_row["status"])
                if current_status is not CaseStatus.PENDING_REVIEW:
                    raise ConflictError(
                        f"Case '{case_id}' is {current_status.value}; "
                        "only pending_review cases can be decided"
                    )
                existing_review = connection.execute(
                    "SELECT review_id FROM human_reviews WHERE case_id = ?",
                    (case_id,),
                ).fetchone()
                if existing_review is not None:
                    raise ConflictError(
                        f"Case '{case_id}' already has a review decision"
                    )
                recommendation_row = connection.execute(
                    """
                    SELECT recommendation_id, status
                    FROM recommendations
                    WHERE case_id = ?
                    ORDER BY created_at DESC, recommendation_id DESC
                    LIMIT 1
                    """,
                    (case_id,),
                ).fetchone()
                if recommendation_row is None:
                    raise ConflictError(
                        f"Case '{case_id}' has no recommendation to review"
                    )
                recommendation_id = str(recommendation_row["recommendation_id"])
                recommendation_status = RecommendationStatus(
                    recommendation_row["status"]
                )
                if recommendation_status is not RecommendationStatus.PENDING_REVIEW:
                    raise ConflictError(
                        f"Recommendation '{recommendation_id}' is not pending review"
                    )

                approved = validated.decision is ReviewDecision.APPROVED
                case_status = CaseStatus.APPROVED if approved else CaseStatus.REJECTED
                recommendation_status = (
                    RecommendationStatus.APPROVED
                    if approved
                    else RecommendationStatus.REJECTED
                )
                connection.execute(
                    """
                    INSERT INTO human_reviews (
                        review_id, case_id, decision, reviewer, notes, decided_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        review_id,
                        case_id,
                        validated.decision.value,
                        validated.reviewer,
                        validated.notes,
                        timestamp,
                    ),
                )
                connection.execute(
                    """
                    UPDATE emergency_cases
                    SET status = ?, updated_at = ?
                    WHERE case_id = ?
                    """,
                    (case_status.value, timestamp, case_id),
                )
                connection.execute(
                    """
                    UPDATE recommendations
                    SET status = ?, updated_at = ?
                    WHERE recommendation_id = ?
                    """,
                    (recommendation_status.value, timestamp, recommendation_id),
                )
                event = AuditEvent(
                    case_id=case_id,
                    event_type=("review_approved" if approved else "review_rejected"),
                    actor=f"operator:{validated.reviewer}",
                    payload={
                        "review_id": review_id,
                        "recommendation_id": recommendation_id,
                        "decision": validated.decision.value,
                    },
                    correlation_id=correlation_id,
                    created_at=decided_at,
                )
                append_audit_event(connection, event)
        finally:
            connection.close()
        return validated.model_copy(
            update={"review_id": review_id, "decided_at": decided_at}
        )


__all__ = [
    "ProtocolChunkRecord",
    "ProtocolDocumentRecord",
    "RecommendationHospitalRecord",
    "RecommendationSourceRecord",
    "SQLiteAmbulanceRepository",
    "SQLiteCaseRepository",
    "SQLiteHospitalRepository",
    "SQLiteProtocolRepository",
    "SQLiteRecommendationRepository",
    "SQLiteReviewRepository",
    "SQLiteRouteRepository",
    "StoredRoute",
]
