"""Offline tests for T1 synthetic graph, resource, and protocol fixtures."""

from __future__ import annotations

import csv
import importlib.util
import json
import math
import sys
from pathlib import Path
from types import ModuleType

from triage.core.enums import AmbulanceStatus, HospitalStatus
from triage.storage.repository import (
    SQLiteAmbulanceRepository,
    SQLiteHospitalRepository,
    SQLiteProtocolRepository,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
GRAPH_DIR = DATA_DIR / "graph"
PROTOCOLS_DIR = DATA_DIR / "protocols"


def _load_script(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * earth_radius_km * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_t1_graph_and_protocols_pass_dataset_validator() -> None:
    """Graph, resources, and protocol provenance validate with zero errors."""
    validate_mod = _load_script(
        "triage_validate_data_t1", REPO_ROOT / "scripts" / "validate_data.py"
    )
    validator = validate_mod.DatasetValidator(DATA_DIR)
    validator._validate_graph()
    validator._validate_protocols()

    assert validator._errors == []
    assert validator._counts["nodes"] == 36
    assert validator._counts["edges"] == 68
    assert validator._counts["ambulances"] == 8
    assert validator._counts["hospitals"] == 5
    assert validator._counts["hospital_facilities"] == 35
    assert validator._counts["protocol_documents"] == 6
    assert any(
        "no protocol documents marked approved" in w for w in validator._warnings
    )


def test_t1_graph_scale_admissibility_and_unreachable_hospital_node() -> None:
    """Synthetic graph meets target scale, speed/admissibility, and one-way rules."""
    nodes = _read_csv_rows(GRAPH_DIR / "nodes.csv")
    edges = _read_csv_rows(GRAPH_DIR / "edges.csv")

    assert 30 <= len(nodes) <= 60
    assert 50 <= len(edges) <= 120

    coords = {
        row["node_id"]: (float(row["latitude"]), float(row["longitude"]))
        for row in nodes
    }
    incoming_directed: dict[str, set[str]] = {node_id: set() for node_id in coords}

    for edge in edges:
        src = edge["source_node_id"]
        dst = edge["target_node_id"]
        dist_km = float(edge["distance_km"])
        time_min = float(edge["travel_time_min"])
        bidir = edge["bidirectional"] == "1"

        straight_km = _haversine_km(*coords[src], *coords[dst])
        implied_speed_kmph = dist_km / (time_min / 60.0)

        assert dist_km > straight_km
        assert 20.0 <= implied_speed_kmph <= 40.0
        assert time_min >= (straight_km / 40.0) * 60.0

        incoming_directed[dst].add(src)
        if bidir:
            incoming_directed[src].add(dst)

    # hosp-005 sits on west_access_clinic with only an outbound one-way edge.
    assert incoming_directed["west_access_clinic"] == set()


def test_t1_resource_coverage_and_exclusion_cases() -> None:
    """Ambulances and hospitals cover all statuses and documented exclusion cases."""
    ambulances = _read_csv_rows(GRAPH_DIR / "ambulances.csv")
    hospitals = _read_csv_rows(GRAPH_DIR / "hospitals.csv")
    facilities = _read_csv_rows(GRAPH_DIR / "hospital_facilities.csv")

    assert 5 <= len(ambulances) <= 10
    assert {row["status"] for row in ambulances} == {
        status.value for status in AmbulanceStatus
    }
    assert any(
        row["status"] == "available" and int(row["crew_count"]) == 0
        for row in ambulances
    )

    assert 3 <= len(hospitals) <= 5
    assert {row["status"] for row in hospitals} == {
        status.value for status in HospitalStatus
    }
    assert any(row["ed_active"] == "0" for row in hospitals)
    assert any(int(row["ed_beds_free"]) == 0 for row in hospitals)

    fac_by_hosp: dict[str, dict[str, bool]] = {}
    for row in facilities:
        fac_by_hosp.setdefault(row["hospital_id"], {})[row["facility_name"]] = (
            row["available"] == "1"
        )
    # Open hospitals differ on cardiac_care vs burn_unit for missing-facility tests.
    assert fac_by_hosp["hosp-001"]["cardiac_care"] is True
    assert fac_by_hosp["hosp-001"]["burn_unit"] is False
    assert fac_by_hosp["hosp-002"]["cardiac_care"] is False
    assert fac_by_hosp["hosp-002"]["burn_unit"] is True


def test_t1_location_aliases_reference_valid_nodes() -> None:
    """Every location alias resolves to an existing node and covers all nodes."""
    nodes = {row["node_id"] for row in _read_csv_rows(GRAPH_DIR / "nodes.csv")}
    payload = json.loads(
        (GRAPH_DIR / "location_aliases.json").read_text(encoding="utf-8")
    )
    assert payload["synthetic"] is True
    aliases: dict[str, str] = payload["aliases"]
    assert aliases
    assert set(aliases.values()) == nodes


def test_t1_protocols_are_draft_without_invented_urls() -> None:
    """Protocol corpus stays in draft approval state with no invented external URLs."""
    payload = json.loads(
        (PROTOCOLS_DIR / "provenance.json").read_text(encoding="utf-8")
    )
    documents = payload["documents"]
    assert 5 <= len(documents) <= 10
    for doc in documents:
        assert doc["approval_status"] == "draft"
        assert doc["source_url"] is None
        assert str(doc["checksum"]).startswith("sha256:")
        assert (PROTOCOLS_DIR / doc["file"]).is_file()


def test_t1_seed_database_loads_idempotently_and_roundtrips(tmp_path: Path) -> None:
    """scripts/seed_db.py seeds T1 fixtures cleanly and repositories read them back."""
    seed_mod = _load_script("triage_seed_db_t1", REPO_ROOT / "scripts" / "seed_db.py")
    db_path = tmp_path / "t1_seed.sqlite3"

    first = seed_mod.seed_database(db_path, DATA_DIR, reset=False)
    second = seed_mod.seed_database(db_path, DATA_DIR, reset=False)
    after_reset = seed_mod.seed_database(db_path, DATA_DIR, reset=True)

    expected = {
        "nodes": 36,
        "edges": 68,
        "ambulances": 8,
        "hospitals": 5,
        "hospital_facilities": 35,
        "protocol_documents": 6,
    }
    assert first == expected
    assert second == expected
    assert after_reset == expected

    ambulances = SQLiteAmbulanceRepository(db_path).list()
    hospitals = SQLiteHospitalRepository(db_path).list()
    protocols = SQLiteProtocolRepository(db_path).list_documents()

    assert len(ambulances) == 8
    assert len(hospitals) == 5
    assert len(protocols) == 6
    assert all(doc.approval_status == "draft" for doc in protocols)
