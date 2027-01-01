"""Tests for deterministic hospital eligibility and ranking behaviour."""

from __future__ import annotations

from pathlib import Path

import pytest

from triage.core.enums import HospitalStatus
from triage.core.models import HospitalInfo
from triage.resources.hospital_service import HospitalService
from triage.routing.graph import Edge, Graph, Node

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _node(node_id: str) -> Node:
    return Node(node_id, f"Node {node_id}", "Synthetic", 23.8, 90.36)


def _graph() -> Graph:
    # Origin O; H1 closer (1), H2/H3 equal (2), X isolated/unreachable.
    return Graph(
        {key: _node(key) for key in ("O", "H1", "H2", "H3", "X")},
        [
            Edge("O", "H1", 1.0, 1.0),
            Edge("O", "H2", 2.0, 2.0),
            Edge("O", "H3", 2.0, 2.0),
        ],
    )


def _hospital(
    hospital_id: str,
    node_id: str,
    *,
    status: HospitalStatus = HospitalStatus.OPEN,
    ed_active: bool = True,
    capacity: int = 10,
    ed_beds_free: int = 4,
    facilities: dict[str, bool] | None = None,
) -> HospitalInfo:
    return HospitalInfo(
        hospital_id=hospital_id,
        name=f"Synthetic Hospital {hospital_id}",
        node_id=node_id,
        ed_active=ed_active,
        capacity=capacity,
        ed_beds_free=ed_beds_free,
        status=status,
        facilities=facilities
        if facilities is not None
        else {"er_basic": True, "cardiac_care": True},
    )


def test_hospital_service_ranks_eligible_by_cost_and_id() -> None:
    service = HospitalService(
        graph=_graph(),
        hospitals=[
            _hospital("hosp-003", "H3"),
            _hospital("hosp-002", "H2"),
            _hospital("hosp-001", "H1"),
        ],
    )
    result = service.recommend("O", frozenset({"er_basic", "cardiac_care"}))
    assert [candidate.hospital_id for candidate in result.ranked] == [
        "hosp-001",
        "hosp-002",
        "hosp-003",
    ]
    assert [candidate.rank for candidate in result.ranked] == [1, 2, 3]
    assert result.ranked[0].estimated_cost_min == pytest.approx(1.0)
    assert result.ranked[0].route.found is True
    assert result.ranked[0].route.path_node_ids == ["O", "H1"]
    assert result.ranked[1].estimated_cost_min == pytest.approx(2.0)
    assert result.required_facilities == ["cardiac_care", "er_basic"]
    assert result.excluded == []
    assert set(service.catalog) == {"hosp-001", "hosp-002", "hosp-003"}


def test_hospital_service_excludes_every_ineligible_reason() -> None:
    service = HospitalService(
        graph=_graph(),
        hospitals=[
            _hospital("hosp-closed", "H1", status=HospitalStatus.CLOSED),
            _hospital("hosp-diversion", "H1", status=HospitalStatus.DIVERSION),
            _hospital("hosp-no-ed", "H1", ed_active=False),
            _hospital("hosp-zero-cap", "H1", capacity=0, ed_beds_free=0),
            _hospital("hosp-zero-beds", "H1", ed_beds_free=0),
            _hospital(
                "hosp-missing-facility",
                "H1",
                facilities={"er_basic": True, "cardiac_care": False},
            ),
            _hospital("hosp-unknown-node", "missing-node"),
            _hospital("hosp-unreachable", "X"),
            _hospital("hosp-ok", "H2"),
        ],
    )
    result = service.recommend("O", frozenset({"er_basic", "cardiac_care"}))
    assert [candidate.hospital_id for candidate in result.ranked] == ["hosp-ok"]
    reasons = {item.resource_id: item.reason for item in result.excluded}
    assert reasons == {
        "hosp-closed": "hospital status is closed",
        "hosp-diversion": "hospital status is diversion",
        "hosp-missing-facility": ("missing required facilities: cardiac_care"),
        "hosp-no-ed": "emergency department is not active",
        "hosp-unknown-node": "hospital location is not in the road graph",
        "hosp-unreachable": "no route from origin to hospital",
        "hosp-zero-beds": "no free emergency beds",
        "hosp-zero-cap": "hospital has no emergency capacity",
    }
    assert all(reason.strip() for reason in reasons.values())


def test_hospital_service_all_excluded_and_invalid_origin() -> None:
    service = HospitalService(
        graph=_graph(),
        hospitals=[
            _hospital("hosp-closed", "H1", status=HospitalStatus.CLOSED),
            _hospital("hosp-unreachable", "X"),
        ],
    )
    none_eligible = service.recommend("O", frozenset({"er_basic"}))
    assert none_eligible.ranked == []
    assert {item.resource_id for item in none_eligible.excluded} == {
        "hosp-closed",
        "hosp-unreachable",
    }

    invalid_origin = service.recommend("missing-origin", frozenset({"er_basic"}))
    assert invalid_origin.ranked == []
    assert {item.resource_id for item in invalid_origin.excluded} == {
        "hosp-closed",
        "hosp-unreachable",
    }
    assert all("origin node" in item.reason for item in invalid_origin.excluded)


def test_hospital_service_against_seeded_synthetic_fixtures(tmp_path: Path) -> None:
    from triage.storage.repository import SQLiteHospitalRepository
    from triage.storage.seed import seed_database

    db_path = tmp_path / "hospitals.sqlite3"
    seed_database(db_path, DATA_DIR)
    graph = Graph.from_data_dir(DATA_DIR)
    hospitals = SQLiteHospitalRepository(db_path).list()
    service = HospitalService(graph=graph, hospitals=hospitals)

    cardiac = service.recommend(
        "mirpur_10",
        frozenset({"er_basic", "cardiac_care"}),
    )
    assert [candidate.hospital_id for candidate in cardiac.ranked] == ["hosp-001"]
    assert cardiac.ranked[0].estimated_cost_min > 0.0
    cardiac_reasons = {item.resource_id: item.reason for item in cardiac.excluded}
    assert "cardiac_care" in cardiac_reasons["hosp-002"]
    assert cardiac_reasons["hosp-003"] == "hospital status is diversion"
    assert cardiac_reasons["hosp-004"] == "hospital status is closed"
    assert cardiac_reasons["hosp-005"] == "no route from origin to hospital"

    burn = service.recommend("mirpur_10", frozenset({"er_basic", "burn_unit"}))
    assert [candidate.hospital_id for candidate in burn.ranked] == ["hosp-002"]
    burn_reasons = {item.resource_id: item.reason for item in burn.excluded}
    assert "burn_unit" in burn_reasons["hosp-001"]
    assert "hosp-005" in burn_reasons
