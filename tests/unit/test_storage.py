"""Tests for the SQLite schema, database helpers and seed script."""

from __future__ import annotations

import csv
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from triage.storage.db import (
    connect,
    get_schema_sql,
    get_schema_version,
    init_db,
    transaction,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SEED_SCRIPT = REPO_ROOT / "scripts" / "seed_db.py"

EXPECTED_TABLES = {
    "schema_version",
    "emergency_cases",
    "patient_information",
    "ambulances",
    "hospitals",
    "hospital_facilities",
    "road_nodes",
    "road_edges",
    "routes",
    "recommendations",
    "recommendation_hospitals",
    "recommendation_sources",
    "protocol_documents",
    "protocol_chunks",
    "audit_logs",
    "human_reviews",
}


def _write_csv(path: Path, fieldnames: list[str], rows: list[list[object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(fieldnames)
        writer.writerows(rows)


def _make_fixture_data(root: Path) -> Path:
    graph = root / "graph"
    protocols = root / "protocols"
    protocols.mkdir(parents=True, exist_ok=True)

    _write_csv(
        graph / "nodes.csv",
        ["node_id", "name", "area", "latitude", "longitude"],
        [
            ["n1", "Synthetic Origin", "North", 23.8000, 90.3600],
            ["n2", "Synthetic Hospital", "Central", 23.8100, 90.3700],
            ["n3", "Synthetic Base", "South", 23.7900, 90.3500],
        ],
    )
    _write_csv(
        graph / "edges.csv",
        [
            "source_node_id",
            "target_node_id",
            "distance_km",
            "travel_time_min",
            "bidirectional",
            "street_name",
        ],
        [
            ["n1", "n2", 2.4, 6.5, 1, "Synthetic Road A"],
            ["n1", "n3", 1.5, 4.0, 1, "Synthetic Road B"],
        ],
    )
    _write_csv(
        graph / "ambulances.csv",
        [
            "ambulance_id",
            "call_sign",
            "status",
            "node_id",
            "vehicle_type",
            "crew_count",
            "speed_kmph",
            "equipment",
            "fuel_pct",
        ],
        [
            [
                "amb-001",
                "AMB-001",
                "available",
                "n3",
                "advanced",
                3,
                42.5,
                '["oxygen","defibrillator"]',
                80,
            ],
            [
                "amb-002",
                "AMB-002",
                "busy",
                "n1",
                "basic",
                2,
                35.0,
                "oxygen|bandage",
                50,
            ],
        ],
    )
    _write_csv(
        graph / "hospitals.csv",
        [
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
        ],
        [
            [
                "hosp-001",
                "Synthetic General Hospital",
                "n2",
                1,
                12,
                5,
                "open",
                23.81,
                90.37,
                "Synthetic fixture only.",
            ]
        ],
    )
    _write_csv(
        graph / "hospital_facilities.csv",
        ["hospital_id", "facility_name", "available"],
        [
            ["hosp-001", "er_basic", 1],
            ["hosp-001", "cardiac_care", 0],
        ],
    )
    provenance = [
        {
            "doc_id": "doc-001",
            "title": "Synthetic Protocol Reference",
            "source_name": "Synthetic academic corpus",
            "source_url": None,
            "license_or_permission": "Synthetic educational material",
            "approval_status": "approved",
            "checksum": "abc123",
            "notes": "Synthetic fixture only.",
        }
    ]
    (protocols / "provenance.json").write_text(
        json.dumps(provenance, indent=2), encoding="utf-8"
    )
    return root


def _run_seed(
    db_path: Path, data_dir: Path, *extra_args: str
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    existing_pythonpath = environment.get("PYTHONPATH")
    src_path = str(REPO_ROOT / "src")
    environment["PYTHONPATH"] = (
        f"{src_path}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else src_path
    )
    return subprocess.run(
        [
            sys.executable,
            str(SEED_SCRIPT),
            "--db-path",
            str(db_path),
            "--data-dir",
            str(data_dir),
            *extra_args,
        ],
        cwd=str(REPO_ROOT),
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _fetch_all(db_path: Path, query: str) -> list[dict[str, object]]:
    connection = sqlite3.connect(str(db_path))
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(query).fetchall()]
    finally:
        connection.close()


def _fetch_scalar(db_path: Path, query: str) -> object:
    connection = sqlite3.connect(str(db_path))
    try:
        row = connection.execute(query).fetchone()
        return row[0] if row is not None else None
    finally:
        connection.close()


def test_init_db_applies_full_schema_and_is_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "nested" / "triage.sqlite3"

    initialized = init_db(db_path)

    assert initialized == db_path
    assert db_path.is_file()
    connection = connect(db_path)
    try:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert EXPECTED_TABLES <= tables
        assert get_schema_version(connection) == 1
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        version_rows = connection.execute(
            "SELECT version, applied_at FROM schema_version"
        ).fetchall()
        assert len(version_rows) == 1
        assert version_rows[0]["version"] == 1
        assert str(version_rows[0]["applied_at"]).endswith("Z")
    finally:
        connection.close()

    init_db(db_path)

    connection = connect(db_path)
    try:
        assert get_schema_version(connection) == 1
        assert (
            connection.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == 1
        )
    finally:
        connection.close()

    schema_sql = get_schema_sql()
    assert "CREATE TABLE IF NOT EXISTS schema_version" in schema_sql
    assert "CREATE TABLE IF NOT EXISTS emergency_cases" in schema_sql
    assert "PRAGMA foreign_keys = ON" in schema_sql


def test_connection_uses_row_factory_and_enforces_foreign_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "triage.sqlite3"
    init_db(db_path)
    connection = connect(db_path)
    try:
        row = connection.execute("SELECT 1 AS value").fetchone()
        assert isinstance(row, sqlite3.Row)
        assert row["value"] == 1
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO patient_information (
                    case_id, symptoms_json, consciousness, breathing,
                    missing_fields_json, extraction_method, updated_at
                )
                VALUES ('missing-case', '[]', 'unknown', 'unknown',
                        '[]', 'regex', '2026-12-24T00:00:00Z')
                """
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO patient_information (
                    case_id, location_node_id, symptoms_json, consciousness,
                    breathing, missing_fields_json, extraction_method, updated_at
                )
                VALUES ('case-001', 'missing-node', '[]', 'unknown', 'unknown',
                        '[]', 'regex', '2026-12-24T00:00:00Z')
                """
            )
    finally:
        connection.close()


def test_transaction_commits_and_rolls_back(tmp_path: Path) -> None:
    db_path = tmp_path / "triage.sqlite3"
    init_db(db_path)
    connection = connect(db_path)
    try:
        with transaction(connection):
            connection.execute(
                """
                INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
                VALUES ('n1', 'Synthetic Node 1', 'North', 23.8, 90.36)
                """
            )

        with pytest.raises(RuntimeError, match="synthetic failure"):
            with transaction(connection):
                connection.execute(
                    """
                    INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
                    VALUES ('n2', 'Synthetic Node 2', 'South', 23.7, 90.35)
                    """
                )
                raise RuntimeError("synthetic failure")
    finally:
        connection.close()

    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM road_nodes") == 1
    assert _fetch_scalar(db_path, "SELECT node_id FROM road_nodes") == "n1"


def test_schema_case_and_patient_constraints(tmp_path: Path) -> None:
    db_path = tmp_path / "triage.sqlite3"
    init_db(db_path)
    connection = connect(db_path)
    timestamp = "2026-12-24T00:00:00Z"
    try:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO emergency_cases (
                    case_id, input_type, status, created_at, updated_at
                )
                VALUES ('case-bad', 'video', 'received', ?, ?)
                """,
                (timestamp, timestamp),
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO emergency_cases (
                    case_id, input_type, status, created_at, updated_at
                )
                VALUES ('case-bad2', 'text', 'pending', ?, ?)
                """,
                (timestamp, timestamp),
            )

        connection.execute(
            """
            INSERT INTO emergency_cases (
                case_id, input_type, status, created_at, updated_at
            )
            VALUES ('case-001', 'text', 'received', ?, ?)
            """,
            (timestamp, timestamp),
        )
        connection.execute(
            """
            INSERT INTO patient_information (
                case_id, symptoms_json, age_years, consciousness, breathing,
                missing_fields_json, extraction_method, confidence, updated_at
            )
            VALUES ('case-001', '["chest_pain"]', 0, 'conscious', 'difficult',
                    '[]', 'regex', 0.8, ?)
            """,
            (timestamp,),
        )

        for age in (-1, 121):
            with pytest.raises(sqlite3.IntegrityError):
                connection.execute(
                    """
                    INSERT INTO patient_information (
                        case_id, symptoms_json, age_years, consciousness,
                        breathing, missing_fields_json, extraction_method,
                        updated_at
                    )
                    VALUES ('case-002', '[]', ?, 'unknown', 'unknown', '[]',
                            'regex', ?)
                    """,
                    (age, timestamp),
                )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO patient_information (
                    case_id, symptoms_json, consciousness, breathing,
                    missing_fields_json, extraction_method, confidence,
                    updated_at
                )
                VALUES ('case-003', '[]', 'unknown', 'unknown', '[]', 'regex',
                        1.1, ?)
                """,
                (timestamp,),
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO patient_information (
                    case_id, symptoms_json, consciousness, breathing,
                    missing_fields_json, extraction_method, updated_at
                )
                VALUES ('case-004', '[]', 'unknown', 'unknown', '[]', 'manual', ?)
                """,
                (timestamp,),
            )
    finally:
        connection.close()

    assert _fetch_scalar(db_path, "SELECT age_years FROM patient_information") == 0


def test_schema_resource_edge_and_review_constraints(tmp_path: Path) -> None:
    db_path = tmp_path / "triage.sqlite3"
    init_db(db_path)
    connection = connect(db_path)
    timestamp = "2026-12-24T00:00:00Z"
    try:
        connection.executemany(
            """
            INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
            VALUES (?, ?, 'Synthetic', 23.8, 90.36)
            """,
            [("n1", "Node 1"), ("n2", "Node 2")],
        )
        connection.execute(
            """
            INSERT INTO road_edges (
                source_node_id, target_node_id, distance_km, travel_time_min,
                bidirectional, street_name
            )
            VALUES ('n1', 'n2', 2.4, 6.5, 1, 'Synthetic Road')
            """
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO road_edges (
                    source_node_id, target_node_id, distance_km, travel_time_min,
                    bidirectional, street_name
                )
                VALUES ('n1', 'n1', 2.4, 6.5, 1, 'Self loop')
                """
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO road_edges (
                    source_node_id, target_node_id, distance_km, travel_time_min,
                    bidirectional, street_name
                )
                VALUES ('n2', 'n1', -1.0, 6.5, 1, 'Negative')
                """
            )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO road_edges (
                    source_node_id, target_node_id, distance_km, travel_time_min,
                    bidirectional, street_name
                )
                VALUES ('n1', 'missing', 2.4, 6.5, 1, 'Bad node')
                """
            )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO ambulances (
                    ambulance_id, call_sign, status, node_id, vehicle_type,
                    crew_count, speed_kmph, equipment_json, fuel_pct
                )
                VALUES ('amb-bad', 'AMB-BAD', 'available', 'n1', 'basic',
                        1, 40.0, '[]', 101)
                """
            )
        connection.execute(
            """
            INSERT INTO ambulances (
                ambulance_id, call_sign, status, node_id, vehicle_type,
                crew_count, speed_kmph, equipment_json, fuel_pct
            )
            VALUES ('amb-001', 'AMB-001', 'available', 'n1', 'advanced',
                    3, 42.5, '[]', 80)
            """
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO ambulances (
                    ambulance_id, call_sign, status, node_id, vehicle_type,
                    crew_count, speed_kmph, equipment_json, fuel_pct
                )
                VALUES ('amb-002', 'AMB-001', 'busy', 'n2', 'basic',
                        2, 35.0, '[]', 50)
                """
            )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO hospitals (
                    hospital_id, name, node_id, ed_active, capacity,
                    ed_beds_free, status
                )
                VALUES ('hosp-bad', 'Bad Hospital', 'n2', 1, 12, 13, 'open')
                """
            )
        connection.execute(
            """
            INSERT INTO hospitals (
                hospital_id, name, node_id, ed_active, capacity, ed_beds_free,
                status, latitude, longitude
            )
            VALUES ('hosp-001', 'Synthetic Hospital', 'n2', 1, 12, 5,
                    'open', 23.8, 90.36)
            """
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO hospitals (
                    hospital_id, name, node_id, ed_active, capacity,
                    ed_beds_free, status, latitude
                )
                VALUES ('hosp-bad2', 'Bad Coordinate', 'n1', 1, 12, 5,
                        'open', 91.0)
                """
            )
        connection.execute(
            """
            INSERT INTO hospital_facilities (hospital_id, facility_name, available)
            VALUES ('hosp-001', 'er_basic', 1)
            """
        )

        connection.execute(
            """
            INSERT INTO emergency_cases (
                case_id, input_type, status, created_at, updated_at
            )
            VALUES ('case-001', 'text', 'pending_review', ?, ?)
            """,
            (timestamp, timestamp),
        )
        connection.execute(
            """
            INSERT INTO human_reviews (
                review_id, case_id, decision, reviewer, notes, decided_at
            )
            VALUES ('review-001', 'case-001', 'approved', 'op-demo',
                    'Synthetic review', ?)
            """,
            (timestamp,),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO human_reviews (
                    review_id, case_id, decision, reviewer, decided_at
                )
                VALUES ('review-002', 'case-001', 'rejected', 'op-demo', ?)
                """,
                (timestamp,),
            )

        connection.execute(
            """
            INSERT INTO audit_logs (
                audit_id, case_id, seq, event_type, actor, payload_json, created_at
            )
            VALUES ('audit-001', 'case-001', 1, 'case_received', 'system', '{}', ?)
            """,
            (timestamp,),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO audit_logs (
                    audit_id, case_id, seq, event_type, actor, payload_json,
                    created_at
                )
                VALUES ('audit-002', 'case-001', 1, 'fields_extracted',
                        'system', '{}', ?)
                """,
                (timestamp,),
            )

        connection.execute(
            """
            INSERT INTO recommendations (
                recommendation_id, case_id, status, summary, reasons_json,
                flags_json, created_at, updated_at
            )
            VALUES ('rec-001', 'case-001', 'pending_review',
                    'Synthetic draft', '[]', '[]', ?, ?)
            """,
            (timestamp, timestamp),
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO recommendation_hospitals (
                    recommendation_id, hospital_id, rank, estimated_cost_min,
                    eligible, reason
                )
                VALUES ('rec-001', 'hosp-001', 1, 9.2, 0, NULL)
                """
            )
        connection.execute(
            """
            INSERT INTO recommendation_hospitals (
                recommendation_id, hospital_id, rank, estimated_cost_min,
                eligible, reason
            )
            VALUES ('rec-001', 'hosp-001', 1, 9.2, 0, 'no_capacity')
            """
        )
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO routes (
                    route_id, case_id, algorithm, origin_node_id,
                    destination_node_id, path_nodes_json, cost_min,
                    explored_nodes, runtime_ms, found
                )
                VALUES ('route-bad', 'case-001', 'astar', 'n1', 'n2', '["n1"]',
                        NULL, 1, 0.1, 1)
                """
            )
        connection.execute(
            """
            INSERT INTO routes (
                route_id, case_id, algorithm, origin_node_id, destination_node_id,
                path_nodes_json, cost_min, distance_km, explored_nodes,
                runtime_ms, found
            )
            VALUES ('route-001', 'case-001', 'astar', 'n1', 'n2',
                    '["n1","n2"]', 6.5, 2.4, 2, 0.1, 1)
            """
        )
    finally:
        connection.close()

    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM audit_logs") == 1
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM human_reviews") == 1


def test_seed_script_loads_fixtures_idempotently_and_reproducibly(
    tmp_path: Path,
) -> None:
    data_dir = _make_fixture_data(tmp_path / "data")
    first_db = tmp_path / "first.sqlite3"
    second_db = tmp_path / "second.sqlite3"

    first_run = _run_seed(first_db, data_dir)
    assert first_run.returncode == 0, first_run.stderr
    assert "Seeded SQLite database" in first_run.stdout
    second_run = _run_seed(second_db, data_dir)
    assert second_run.returncode == 0, second_run.stderr

    expected_counts = {
        "road_nodes": 3,
        "road_edges": 2,
        "ambulances": 2,
        "hospitals": 1,
        "hospital_facilities": 2,
        "protocol_documents": 1,
    }
    for table, expected in expected_counts.items():
        assert _fetch_scalar(first_db, f"SELECT COUNT(*) FROM {table}") == expected
        assert _fetch_scalar(second_db, f"SELECT COUNT(*) FROM {table}") == expected

    ambulance = _fetch_all(
        first_db, "SELECT * FROM ambulances WHERE ambulance_id = 'amb-001'"
    )[0]
    assert ambulance["status"] == "available"
    assert json.loads(str(ambulance["equipment_json"])) == [
        "oxygen",
        "defibrillator",
    ]
    second_ambulance = _fetch_all(
        first_db, "SELECT * FROM ambulances WHERE ambulance_id = 'amb-002'"
    )[0]
    assert json.loads(str(second_ambulance["equipment_json"])) == [
        "oxygen",
        "bandage",
    ]
    facility = _fetch_all(
        first_db,
        "SELECT * FROM hospital_facilities WHERE facility_name = 'cardiac_care'",
    )[0]
    assert facility["available"] == 0
    protocol = _fetch_all(first_db, "SELECT * FROM protocol_documents")[0]
    assert protocol["doc_id"] == "doc-001"
    assert protocol["approval_status"] == "approved"

    for table in (
        "road_nodes",
        "road_edges",
        "ambulances",
        "hospitals",
        "hospital_facilities",
    ):
        assert _fetch_all(first_db, f"SELECT * FROM {table}") == _fetch_all(
            second_db, f"SELECT * FROM {table}"
        )
    first_protocol = _fetch_all(
        first_db,
        "SELECT doc_id, title, source_name, source_url, approval_status, "
        "checksum, notes FROM protocol_documents",
    )
    second_protocol = _fetch_all(
        second_db,
        "SELECT doc_id, title, source_name, source_url, approval_status, "
        "checksum, notes FROM protocol_documents",
    )
    assert first_protocol == second_protocol

    rerun = _run_seed(first_db, data_dir)
    assert rerun.returncode == 0, rerun.stderr
    for table, expected in expected_counts.items():
        assert _fetch_scalar(first_db, f"SELECT COUNT(*) FROM {table}") == expected
    assert _fetch_all(first_db, "SELECT * FROM road_nodes") == _fetch_all(
        second_db, "SELECT * FROM road_nodes"
    )


def test_seed_script_reset_clears_existing_data_and_dependents(tmp_path: Path) -> None:
    data_dir = _make_fixture_data(tmp_path / "data")
    db_path = tmp_path / "triage.sqlite3"
    seeded = _run_seed(db_path, data_dir)
    assert seeded.returncode == 0, seeded.stderr

    connection = connect(db_path)
    timestamp = "2026-12-24T00:00:00Z"
    try:
        with transaction(connection):
            connection.execute(
                """
                INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
                VALUES ('n-extra', 'Extra Node', 'North', 23.8, 90.36)
                """
            )
            connection.execute(
                """
                INSERT INTO emergency_cases (
                    case_id, input_type, status, created_at, updated_at
                )
                VALUES ('case-extra', 'text', 'pending_review', ?, ?)
                """,
                (timestamp, timestamp),
            )
            connection.execute(
                """
                INSERT INTO patient_information (
                    case_id, symptoms_json, consciousness, breathing,
                    missing_fields_json, extraction_method, updated_at
                )
                VALUES ('case-extra', '[]', 'unknown', 'unknown', '[]',
                        'regex', ?)
                """,
                (timestamp,),
            )
            connection.execute(
                """
                INSERT INTO audit_logs (
                    audit_id, case_id, seq, event_type, actor, payload_json,
                    created_at
                )
                VALUES ('audit-extra', 'case-extra', 1, 'case_received',
                        'system', '{}', ?)
                """,
                (timestamp,),
            )
            connection.execute(
                """
                INSERT INTO human_reviews (
                    review_id, case_id, decision, reviewer, decided_at
                )
                VALUES ('review-extra', 'case-extra', 'rejected', 'op-demo', ?)
                """,
                (timestamp,),
            )
    finally:
        connection.close()

    reset = _run_seed(db_path, data_dir, "--reset")
    assert reset.returncode == 0, reset.stderr

    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM road_nodes") == 3
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM road_edges") == 2
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM emergency_cases") == 0
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM patient_information") == 0
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM audit_logs") == 0
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM human_reviews") == 0
    assert (
        _fetch_scalar(
            db_path, "SELECT COUNT(*) FROM road_nodes WHERE node_id='n-extra'"
        )
        == 0
    )
    assert [
        row["edge_id"]
        for row in _fetch_all(
            db_path, "SELECT edge_id FROM road_edges ORDER BY edge_id"
        )
    ] == [1, 2]
    assert _fetch_scalar(db_path, "SELECT MAX(version) FROM schema_version") == 1


def test_seed_script_rolls_back_all_writes_on_fixture_constraint_failure(
    tmp_path: Path,
) -> None:
    data_dir = _make_fixture_data(tmp_path / "data")
    _write_csv(
        data_dir / "graph" / "ambulances.csv",
        [
            "ambulance_id",
            "call_sign",
            "status",
            "node_id",
            "vehicle_type",
            "crew_count",
            "speed_kmph",
            "equipment",
            "fuel_pct",
        ],
        [
            [
                "amb-001",
                "AMB-001",
                "available",
                "missing-node",
                "advanced",
                3,
                42.5,
                "oxygen",
                80,
            ]
        ],
    )
    db_path = tmp_path / "triage.sqlite3"

    result = _run_seed(db_path, data_dir)

    assert result.returncode != 0
    assert "error:" in result.stderr
    assert db_path.is_file()
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM road_nodes") == 0
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM road_edges") == 0
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM ambulances") == 0
    assert _fetch_scalar(db_path, "SELECT MAX(version) FROM schema_version") == 1


def test_seed_script_missing_fixtures_and_init_only(tmp_path: Path) -> None:
    empty_data_dir = tmp_path / "empty-data"
    empty_data_dir.mkdir()
    db_path = tmp_path / "missing-fixtures.sqlite3"

    failed = _run_seed(db_path, empty_data_dir)

    assert failed.returncode != 0
    assert "Missing required fixture file" in failed.stderr
    assert not db_path.exists()

    init_db_path = tmp_path / "schema-only.sqlite3"
    initialized = _run_seed(init_db_path, empty_data_dir, "--init-only")

    assert initialized.returncode == 0, initialized.stderr
    assert init_db_path.is_file()
    assert _fetch_scalar(init_db_path, "SELECT MAX(version) FROM schema_version") == 1
    assert _fetch_scalar(init_db_path, "SELECT COUNT(*) FROM road_nodes") == 0


def test_seed_script_rejects_malformed_fixture_values(tmp_path: Path) -> None:
    data_dir = _make_fixture_data(tmp_path / "data")
    _write_csv(
        data_dir / "graph" / "edges.csv",
        [
            "source_node_id",
            "target_node_id",
            "distance_km",
            "travel_time_min",
            "bidirectional",
            "street_name",
        ],
        [
            ["n1", "n2", "not-a-number", 6.5, 1, "Synthetic Road A"],
        ],
    )
    db_path = tmp_path / "triage.sqlite3"

    result = _run_seed(db_path, data_dir)

    assert result.returncode != 0
    assert "distance_km" in result.stderr
    assert not db_path.exists()


def test_seed_script_protocol_provenance_is_optional(tmp_path: Path) -> None:
    data_dir = _make_fixture_data(tmp_path / "data")
    (data_dir / "protocols" / "provenance.json").unlink()
    db_path = tmp_path / "triage.sqlite3"

    result = _run_seed(db_path, data_dir)

    assert result.returncode == 0, result.stderr
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM road_nodes") == 3
    assert _fetch_scalar(db_path, "SELECT COUNT(*) FROM protocol_documents") == 0
