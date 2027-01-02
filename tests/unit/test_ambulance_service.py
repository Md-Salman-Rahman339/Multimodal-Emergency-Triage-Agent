"""Tests for the deterministic simulated ambulance selection service."""

from __future__ import annotations

from pathlib import Path

import pytest

from triage.core.enums import AmbulanceStatus, VehicleType
from triage.core.models import AmbulanceInfo
from triage.resources.ambulance_service import AmbulanceService
from triage.routing.graph import Edge, Graph, Node

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _node(node_id: str) -> Node:
    return Node(node_id, f"Node {node_id}", "Synthetic", 23.8, 90.36)


def _graph() -> Graph:
    # Origin A; B/C/D/E reachable; X is an isolated unreachable component.
    return Graph(
        {key: _node(key) for key in ("A", "B", "C", "D", "E", "X")},
        [
            Edge("B", "A", 1.0, 1.0),
            Edge("C", "A", 2.0, 2.0),
            Edge("D", "A", 2.0, 2.0),
            Edge("E", "A", 1.0, 1.0),
        ],
    )


def _ambulance(
    ambulance_id: str,
    node_id: str,
    *,
    status: AmbulanceStatus = AmbulanceStatus.AVAILABLE,
    crew_count: int = 2,
) -> AmbulanceInfo:
    return AmbulanceInfo(
        ambulance_id=ambulance_id,
        call_sign=f"CALL-{ambulance_id}",
        status=status,
        node_id=node_id,
        vehicle_type=VehicleType.BASIC,
        crew_count=crew_count,
        speed_kmph=35.0,
        equipment=["oxygen"],
        fuel_pct=80,
    )


def test_ambulance_service_selects_lowest_cost_and_keeps_candidates() -> None:
    service = AmbulanceService(
        graph=_graph(),
        ambulances=[
            _ambulance("amb-002", "C"),
            _ambulance("amb-001", "B"),
            _ambulance("amb-003", "B"),
        ],
    )
    result = service.recommend("A")
    assert result.selected_ambulance_id == "amb-001"
    assert result.candidates == ["amb-001", "amb-002", "amb-003"]
    assert result.selected_route is not None
    assert result.selected_route.found is True
    assert result.selected_route.cost_min == pytest.approx(1.0)
    assert result.selected_route.path_node_ids == ["B", "A"]
    assert result.dijkstra_route is not None
    assert result.dijkstra_route.cost_min == pytest.approx(1.0)
    assert result.excluded == []
    assert set(service.catalog) == {"amb-001", "amb-002", "amb-003"}


def test_ambulance_service_tie_breaks_by_ambulance_id() -> None:
    service = AmbulanceService(
        graph=_graph(),
        ambulances=[
            _ambulance("amb-010", "B"),
            _ambulance("amb-002", "E"),
        ],
    )
    result = service.recommend("A")
    assert result.candidates == ["amb-002", "amb-010"]
    assert result.selected_ambulance_id == "amb-002"


def test_ambulance_service_excludes_unavailable_crewless_and_unreachable() -> None:
    service = AmbulanceService(
        graph=_graph(),
        ambulances=[
            _ambulance("amb-busy", "B", status=AmbulanceStatus.BUSY),
            _ambulance("amb-offline", "B", status=AmbulanceStatus.OFFLINE),
            _ambulance("amb-maint", "B", status=AmbulanceStatus.MAINTENANCE),
            _ambulance("amb-nocrew", "B", crew_count=0),
            _ambulance("amb-unknown-node", "missing-node"),
            _ambulance("amb-unreachable", "X"),
            _ambulance("amb-ok", "D"),
        ],
    )
    result = service.recommend("A")
    assert result.selected_ambulance_id == "amb-ok"
    assert result.candidates == ["amb-ok"]
    reasons = {item.resource_id: item.reason for item in result.excluded}
    assert reasons == {
        "amb-busy": "status is busy",
        "amb-maint": "status is maintenance",
        "amb-nocrew": "no crew available",
        "amb-offline": "status is offline",
        "amb-unknown-node": "ambulance location is not in the road graph",
        "amb-unreachable": "no route from ambulance location to origin",
    }
    assert all(reason.strip() for reason in reasons.values())


def test_ambulance_service_all_excluded_returns_none_with_reasons() -> None:
    service = AmbulanceService(
        graph=_graph(),
        ambulances=[
            _ambulance("amb-busy", "B", status=AmbulanceStatus.BUSY),
            _ambulance("amb-nocrew", "B", crew_count=0),
        ],
    )
    result = service.recommend("A")
    assert result.selected_ambulance_id is None
    assert result.selected_route is None
    assert result.dijkstra_route is None
    assert result.candidates == []
    assert {item.resource_id for item in result.excluded} == {
        "amb-busy",
        "amb-nocrew",
    }


def test_ambulance_service_invalid_origin_excludes_everything() -> None:
    service = AmbulanceService(
        graph=_graph(),
        ambulances=[_ambulance("amb-001", "B"), _ambulance("amb-002", "C")],
    )
    result = service.recommend("missing-origin")
    assert result.selected_ambulance_id is None
    assert result.candidates == []
    assert {item.resource_id for item in result.excluded} == {
        "amb-001",
        "amb-002",
    }
    assert all("origin node" in item.reason for item in result.excluded)


def test_ambulance_service_against_seeded_synthetic_fixtures(tmp_path: Path) -> None:
    from triage.storage.repository import SQLiteAmbulanceRepository
    from triage.storage.seed import seed_database

    db_path = tmp_path / "ambulances.sqlite3"
    seed_database(db_path, DATA_DIR)
    graph = Graph.from_data_dir(DATA_DIR)
    ambulances = SQLiteAmbulanceRepository(db_path).list()
    service = AmbulanceService(graph=graph, ambulances=ambulances)
    result = service.recommend("mirpur_10")
    assert result.selected_ambulance_id is not None
    selected = service.catalog[result.selected_ambulance_id]
    assert selected.status is AmbulanceStatus.AVAILABLE
    assert selected.crew_count > 0
    assert result.selected_route is not None
    assert result.selected_route.found is True
    assert result.dijkstra_route is not None
    assert result.selected_route.cost_min == pytest.approx(
        result.dijkstra_route.cost_min or 0.0
    )
    excluded_ids = {item.resource_id for item in result.excluded}
    assert "amb-005" in excluded_ids
    assert "amb-006" in excluded_ids
    assert "amb-007" in excluded_ids
    assert "amb-008" in excluded_ids
    assert result.selected_ambulance_id not in excluded_ids
