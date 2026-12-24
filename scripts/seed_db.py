"""Seed a local development database with synthetic academic fixtures.

Graph and resource CSVs are read from ``<data-dir>/graph/`` using the formats in
``docs/08_DATASET_DESIGN.md``. An optional ``<data-dir>/protocols/provenance.json``
seeds protocol document metadata. All writes run in one transaction; reruns upsert
the same rows, and ``--reset`` clears data tables first. No real patient data or
secrets belong in these fixture files.
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from triage.config.settings import Settings
from triage.storage.db import connect, init_db, transaction


class SeedDataError(ValueError):
    """Raised when synthetic seed fixture files are missing or malformed."""


@dataclass(frozen=True)
class SeedBundle:
    """Parsed synthetic fixture rows ready for transactional insertion."""

    nodes: list[dict[str, object]]
    edges: list[dict[str, object]]
    ambulances: list[dict[str, object]]
    hospitals: list[dict[str, object]]
    facilities: list[dict[str, object]]
    protocol_documents: list[dict[str, object]]


def _read_csv(
    path: Path, required_columns: tuple[str, ...]
) -> list[tuple[int, dict[str, str]]]:
    if not path.is_file():
        raise SeedDataError(f"Missing required fixture file: {path}")
    rows: list[tuple[int, dict[str, str]]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise SeedDataError(f"{path}: file has no header row")
        missing = [
            column for column in required_columns if column not in reader.fieldnames
        ]
        if missing:
            raise SeedDataError(
                f"{path}: missing required column(s): {', '.join(missing)}"
            )
        for line_number, raw_row in enumerate(reader, start=2):
            row = {
                key: value if value is not None else ""
                for key, value in raw_row.items()
                if key is not None
            }
            if not any(value.strip() for value in row.values()):
                continue
            rows.append((line_number, row))
    return rows


def _required_text(
    row: dict[str, str], column: str, path: Path, line_number: int
) -> str:
    value = row.get(column, "").strip()
    if not value:
        raise SeedDataError(
            f"{path}:{line_number}: column '{column}' must not be empty"
        )
    return value


def _optional_text(row: dict[str, str], column: str) -> str | None:
    value = row.get(column, "").strip()
    return value or None


def _parse_int(row: dict[str, str], column: str, path: Path, line_number: int) -> int:
    raw = _required_text(row, column, path, line_number)
    try:
        return int(raw)
    except ValueError as exc:
        raise SeedDataError(
            f"{path}:{line_number}: column '{column}' must be an integer, got {raw!r}"
        ) from exc


def _parse_optional_float(
    row: dict[str, str], column: str, path: Path, line_number: int
) -> float | None:
    raw = row.get(column, "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError as exc:
        raise SeedDataError(
            f"{path}:{line_number}: column '{column}' must be a number, got {raw!r}"
        ) from exc


def _parse_float(
    row: dict[str, str], column: str, path: Path, line_number: int
) -> float:
    raw = _required_text(row, column, path, line_number)
    try:
        return float(raw)
    except ValueError as exc:
        raise SeedDataError(
            f"{path}:{line_number}: column '{column}' must be a number, got {raw!r}"
        ) from exc


def _parse_bool_int(
    row: dict[str, str], column: str, path: Path, line_number: int
) -> int:
    raw = _required_text(row, column, path, line_number).lower()
    if raw in {"1", "true", "yes", "y", "t"}:
        return 1
    if raw in {"0", "false", "no", "n", "f"}:
        return 0
    raise SeedDataError(
        f"{path}:{line_number}: column '{column}' must be 0/1 or true/false, "
        f"got {raw!r}"
    )


def _parse_equipment(row: dict[str, str], path: Path, line_number: int) -> str:
    raw = row.get("equipment", "").strip()
    if not raw:
        return "[]"
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SeedDataError(
                f"{path}:{line_number}: column 'equipment' is not valid JSON"
            ) from exc
        if not isinstance(parsed, list) or not all(
            isinstance(item, str) and item.strip() for item in parsed
        ):
            raise SeedDataError(
                f"{path}:{line_number}: column 'equipment' must be a list of strings"
            )
        return json.dumps([item.strip() for item in parsed], ensure_ascii=False)
    items = [item.strip() for item in raw.replace("|", ";").split(";") if item.strip()]
    return json.dumps(items, ensure_ascii=False)


def _load_protocol_documents(path: Path) -> list[dict[str, object]]:
    if not path.is_file():
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SeedDataError(f"{path}: invalid JSON: {exc}") from exc

    entries: list[dict[str, Any]]
    if isinstance(payload, list):
        if not all(isinstance(item, dict) for item in payload):
            raise SeedDataError(f"{path}: every provenance entry must be an object")
        entries = [dict(item) for item in payload]
    elif isinstance(payload, dict):
        documents = payload.get("documents")
        if isinstance(documents, list):
            if not all(isinstance(item, dict) for item in documents):
                raise SeedDataError(f"{path}: every document entry must be an object")
            entries = [dict(item) for item in documents]
        else:
            entries = []
            for key, value in payload.items():
                if not isinstance(value, dict):
                    raise SeedDataError(
                        f"{path}: entry '{key}' must be an object or use a "
                        "documents list"
                    )
                entry = dict(value)
                entry.setdefault("doc_id", key)
                entries.append(entry)
    else:
        raise SeedDataError(
            f"{path}: expected a JSON list, object, or documents object"
        )

    loaded_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    documents: list[dict[str, object]] = []
    for index, entry in enumerate(entries, start=1):
        required = ("doc_id", "title", "source_name", "approval_status", "checksum")
        missing = [
            field
            for field in required
            if not isinstance(entry.get(field), str) or not str(entry[field]).strip()
        ]
        if missing:
            raise SeedDataError(
                f"{path}: entry {index} missing non-empty field(s): "
                f"{', '.join(missing)}"
            )
        approval_status = str(entry["approval_status"]).strip()
        if approval_status not in {"approved", "draft", "rejected"}:
            raise SeedDataError(
                f"{path}: entry {index} has invalid approval_status {approval_status!r}"
            )
        source_url = entry.get("source_url")
        notes = entry.get("notes")
        added_at = entry.get("added_at")
        documents.append(
            {
                "doc_id": str(entry["doc_id"]).strip(),
                "title": str(entry["title"]).strip(),
                "source_name": str(entry["source_name"]).strip(),
                "source_url": (
                    str(source_url).strip()
                    if isinstance(source_url, str) and source_url.strip()
                    else None
                ),
                "approval_status": approval_status,
                "checksum": str(entry["checksum"]).strip(),
                "added_at": (
                    str(added_at).strip()
                    if isinstance(added_at, str) and added_at.strip()
                    else loaded_at
                ),
                "notes": (
                    str(notes).strip()
                    if isinstance(notes, str) and notes.strip()
                    else None
                ),
            }
        )
    return documents


def load_seed_data(data_dir: Path) -> SeedBundle:
    """Parse synthetic fixture files without touching any database."""
    graph_dir = data_dir / "graph"
    graph_files = {
        "nodes": graph_dir / "nodes.csv",
        "edges": graph_dir / "edges.csv",
        "ambulances": graph_dir / "ambulances.csv",
        "hospitals": graph_dir / "hospitals.csv",
        "facilities": graph_dir / "hospital_facilities.csv",
    }
    missing = [str(path) for path in graph_files.values() if not path.is_file()]
    if missing:
        raise SeedDataError("Missing required fixture file(s): " + ", ".join(missing))

    nodes: list[dict[str, object]] = []
    nodes_path = graph_files["nodes"]
    for line_number, row in _read_csv(
        nodes_path, ("node_id", "name", "area", "latitude", "longitude")
    ):
        nodes.append(
            {
                "node_id": _required_text(row, "node_id", nodes_path, line_number),
                "name": _required_text(row, "name", nodes_path, line_number),
                "area": _required_text(row, "area", nodes_path, line_number),
                "latitude": _parse_float(row, "latitude", nodes_path, line_number),
                "longitude": _parse_float(row, "longitude", nodes_path, line_number),
            }
        )

    edges: list[dict[str, object]] = []
    edges_path = graph_files["edges"]
    for line_number, row in _read_csv(
        edges_path,
        (
            "source_node_id",
            "target_node_id",
            "distance_km",
            "travel_time_min",
            "bidirectional",
            "street_name",
        ),
    ):
        edges.append(
            {
                "source_node_id": _required_text(
                    row, "source_node_id", edges_path, line_number
                ),
                "target_node_id": _required_text(
                    row, "target_node_id", edges_path, line_number
                ),
                "distance_km": _parse_float(
                    row, "distance_km", edges_path, line_number
                ),
                "travel_time_min": _parse_float(
                    row, "travel_time_min", edges_path, line_number
                ),
                "bidirectional": _parse_bool_int(
                    row, "bidirectional", edges_path, line_number
                ),
                "street_name": _optional_text(row, "street_name"),
            }
        )

    ambulances: list[dict[str, object]] = []
    ambulances_path = graph_files["ambulances"]
    for line_number, row in _read_csv(
        ambulances_path,
        (
            "ambulance_id",
            "call_sign",
            "status",
            "node_id",
            "vehicle_type",
            "crew_count",
            "speed_kmph",
            "equipment",
            "fuel_pct",
        ),
    ):
        ambulances.append(
            {
                "ambulance_id": _required_text(
                    row, "ambulance_id", ambulances_path, line_number
                ),
                "call_sign": _required_text(
                    row, "call_sign", ambulances_path, line_number
                ),
                "status": _required_text(row, "status", ambulances_path, line_number),
                "node_id": _required_text(row, "node_id", ambulances_path, line_number),
                "vehicle_type": _required_text(
                    row, "vehicle_type", ambulances_path, line_number
                ),
                "crew_count": _parse_int(
                    row, "crew_count", ambulances_path, line_number
                ),
                "speed_kmph": _parse_float(
                    row, "speed_kmph", ambulances_path, line_number
                ),
                "equipment_json": _parse_equipment(row, ambulances_path, line_number),
                "fuel_pct": _parse_int(row, "fuel_pct", ambulances_path, line_number),
            }
        )

    hospitals: list[dict[str, object]] = []
    hospitals_path = graph_files["hospitals"]
    for line_number, row in _read_csv(
        hospitals_path,
        (
            "hospital_id",
            "name",
            "node_id",
            "ed_active",
            "capacity",
            "ed_beds_free",
            "status",
            "latitude",
            "longitude",
            "notes",
        ),
    ):
        hospitals.append(
            {
                "hospital_id": _required_text(
                    row, "hospital_id", hospitals_path, line_number
                ),
                "name": _required_text(row, "name", hospitals_path, line_number),
                "node_id": _required_text(row, "node_id", hospitals_path, line_number),
                "ed_active": _parse_bool_int(
                    row, "ed_active", hospitals_path, line_number
                ),
                "capacity": _parse_int(row, "capacity", hospitals_path, line_number),
                "ed_beds_free": _parse_int(
                    row, "ed_beds_free", hospitals_path, line_number
                ),
                "status": _required_text(row, "status", hospitals_path, line_number),
                "latitude": _parse_optional_float(
                    row, "latitude", hospitals_path, line_number
                ),
                "longitude": _parse_optional_float(
                    row, "longitude", hospitals_path, line_number
                ),
                "notes": _optional_text(row, "notes"),
            }
        )

    facilities: list[dict[str, object]] = []
    facilities_path = graph_files["facilities"]
    for line_number, row in _read_csv(
        facilities_path, ("hospital_id", "facility_name", "available")
    ):
        facilities.append(
            {
                "hospital_id": _required_text(
                    row, "hospital_id", facilities_path, line_number
                ),
                "facility_name": _required_text(
                    row, "facility_name", facilities_path, line_number
                ),
                "available": _parse_bool_int(
                    row, "available", facilities_path, line_number
                ),
            }
        )

    protocol_documents = _load_protocol_documents(
        data_dir / "protocols" / "provenance.json"
    )
    return SeedBundle(
        nodes=nodes,
        edges=edges,
        ambulances=ambulances,
        hospitals=hospitals,
        facilities=facilities,
        protocol_documents=protocol_documents,
    )


def _clear_data_tables(connection: sqlite3.Connection) -> None:
    for table in (
        "recommendation_sources",
        "recommendation_hospitals",
        "recommendations",
        "human_reviews",
        "audit_logs",
        "routes",
        "patient_information",
        "protocol_chunks",
        "protocol_documents",
        "hospital_facilities",
        "hospitals",
        "ambulances",
        "road_edges",
        "road_nodes",
        "emergency_cases",
    ):
        connection.execute(f"DELETE FROM {table}")
    connection.execute("DELETE FROM sqlite_sequence WHERE name = 'road_edges'")


def _apply_bundle(connection: sqlite3.Connection, bundle: SeedBundle) -> None:
    connection.executemany(
        """
        INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
        VALUES (:node_id, :name, :area, :latitude, :longitude)
        ON CONFLICT(node_id) DO UPDATE SET
            name = excluded.name,
            area = excluded.area,
            latitude = excluded.latitude,
            longitude = excluded.longitude
        """,
        bundle.nodes,
    )
    connection.executemany(
        """
        INSERT INTO road_edges (
            source_node_id, target_node_id, distance_km, travel_time_min,
            bidirectional, street_name
        )
        VALUES (
            :source_node_id, :target_node_id, :distance_km, :travel_time_min,
            :bidirectional, :street_name
        )
        ON CONFLICT(source_node_id, target_node_id) DO UPDATE SET
            distance_km = excluded.distance_km,
            travel_time_min = excluded.travel_time_min,
            bidirectional = excluded.bidirectional,
            street_name = excluded.street_name
        """,
        bundle.edges,
    )
    connection.executemany(
        """
        INSERT INTO ambulances (
            ambulance_id, call_sign, status, node_id, vehicle_type,
            crew_count, speed_kmph, equipment_json, fuel_pct
        )
        VALUES (
            :ambulance_id, :call_sign, :status, :node_id, :vehicle_type,
            :crew_count, :speed_kmph, :equipment_json, :fuel_pct
        )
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
        bundle.ambulances,
    )
    connection.executemany(
        """
        INSERT INTO hospitals (
            hospital_id, name, node_id, ed_active, capacity, ed_beds_free,
            status, latitude, longitude, notes
        )
        VALUES (
            :hospital_id, :name, :node_id, :ed_active, :capacity, :ed_beds_free,
            :status, :latitude, :longitude, :notes
        )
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
        bundle.hospitals,
    )
    connection.executemany(
        """
        INSERT INTO hospital_facilities (hospital_id, facility_name, available)
        VALUES (:hospital_id, :facility_name, :available)
        ON CONFLICT(hospital_id, facility_name) DO UPDATE SET
            available = excluded.available
        """,
        bundle.facilities,
    )
    connection.executemany(
        """
        INSERT INTO protocol_documents (
            doc_id, title, source_name, source_url, approval_status,
            checksum, added_at, notes
        )
        VALUES (
            :doc_id, :title, :source_name, :source_url, :approval_status,
            :checksum, :added_at, :notes
        )
        ON CONFLICT(doc_id) DO UPDATE SET
            title = excluded.title,
            source_name = excluded.source_name,
            source_url = excluded.source_url,
            approval_status = excluded.approval_status,
            checksum = excluded.checksum,
            notes = excluded.notes
        """,
        bundle.protocol_documents,
    )


def seed_database(
    db_path: str | Path, data_dir: Path, *, reset: bool = False
) -> dict[str, int]:
    """Parse fixtures and upsert them into SQLite within one transaction."""
    bundle = load_seed_data(data_dir)
    init_db(db_path)
    connection = connect(db_path)
    try:
        with transaction(connection):
            if reset:
                _clear_data_tables(connection)
            _apply_bundle(connection, bundle)
    finally:
        connection.close()
    return {
        "nodes": len(bundle.nodes),
        "edges": len(bundle.edges),
        "ambulances": len(bundle.ambulances),
        "hospitals": len(bundle.hospitals),
        "hospital_facilities": len(bundle.facilities),
        "protocol_documents": len(bundle.protocol_documents),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Seed a local SQLite database with synthetic triage fixtures."
    )
    parser.add_argument(
        "--db-path",
        type=Path,
        default=None,
        help="SQLite database path (defaults to DB_PATH from settings/.env)",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Directory containing graph/ and optional protocols/ fixtures",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing data-table rows before seeding (destructive)",
    )
    parser.add_argument(
        "--init-only",
        action="store_true",
        help="Create/apply the schema only and exit without loading fixtures",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    db_path = args.db_path if args.db_path is not None else Settings().db_path
    try:
        if args.init_only:
            init_db(db_path)
            print(f"Initialized SQLite schema at {db_path}")
            return 0
        summary = seed_database(db_path, args.data_dir, reset=args.reset)
    except (SeedDataError, sqlite3.Error, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Seeded SQLite database at {db_path}")
    for name, count in summary.items():
        print(f"  {name}: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
