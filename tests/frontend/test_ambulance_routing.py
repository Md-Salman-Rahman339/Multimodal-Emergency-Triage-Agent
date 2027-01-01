"""Tests for routing display helpers and the Ambulance Routing page."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.utils.clients import APIError
from app.utils.routing_views import (
    build_ambulance_rows,
    build_comparison_rows,
    build_routing_overview,
    find_selected_ambulance,
    format_path,
    select_route_pair,
)
from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

PAGE_PATH = (
    Path(__file__).resolve().parents[2] / "app" / "pages" / "4_Ambulance_Routing.py"
)


def _route(
    *,
    algorithm: str,
    ambulance_id: str | None = "amb-001",
    found: bool = True,
    cost: float | None = 4.2,
    explored: int = 3,
) -> dict[str, Any]:
    result: dict[str, Any] = {
        "found": found,
        "path_node_ids": ["mirpur_1", "mirpur_10"] if found else [],
        "cost_min": cost if found else None,
        "distance_km": 2.1 if found else None,
        "explored_nodes": explored,
        "runtime_ms": 0.5,
    }
    return {
        "route_id": f"route-{algorithm}",
        "case_id": "case-1",
        "algorithm": algorithm,
        "origin_node_id": "mirpur_1",
        "destination_node_id": "mirpur_10",
        "ambulance_id": ambulance_id,
        "result": result,
    }


def test_ambulance_rows_include_unavailable_units_and_backend_selection() -> None:
    ambulances = [
        {
            "ambulance_id": "amb-001",
            "call_sign": "SYN-ALPHA",
            "status": "available",
            "node_id": "mirpur_1",
            "vehicle_type": "advanced",
            "crew_count": 3,
            "speed_kmph": 45.0,
            "fuel_pct": 82,
            "equipment": ["oxygen", "defibrillator"],
        },
        {
            "ambulance_id": "amb-002",
            "call_sign": "SYN-BRAVO",
            "status": "busy",
            "node_id": "mirpur_2",
            "vehicle_type": "basic",
            "crew_count": 2,
            "speed_kmph": 38.0,
            "fuel_pct": 55,
            "equipment": [],
        },
        {"call_sign": "missing-id"},
    ]
    rows = build_ambulance_rows(ambulances, selected_ambulance_id="amb-001")
    assert len(rows) == 2
    assert rows[0]["selected"] == "Selected by backend"
    assert rows[0]["status"] == "Available"
    assert rows[0]["equipment"] == "oxygen, defibrillator"
    assert rows[1]["selected"] == ""
    assert rows[1]["status"] == "Busy"
    assert rows[1]["equipment"] == "None reported"
    assert find_selected_ambulance(ambulances, "amb-002") == ambulances[1]
    assert find_selected_ambulance(ambulances, "missing") is None
    assert find_selected_ambulance(ambulances, None) is None


def test_select_route_pair_prefers_selected_ambulance_and_latest() -> None:
    detail = {
        "routes": [
            _route(algorithm="astar", ambulance_id="amb-001", explored=3),
            _route(algorithm="astar", ambulance_id="amb-002", explored=9),
            _route(algorithm="dijkstra", ambulance_id="amb-001", explored=4),
        ]
    }
    astar, dijkstra = select_route_pair(detail, "amb-001")
    assert astar is not None
    assert astar["ambulance_id"] == "amb-001"
    assert astar["result"]["explored_nodes"] == 3
    assert dijkstra is not None
    assert dijkstra["algorithm"] == "dijkstra"
    fallback_astar, fallback_dijkstra = select_route_pair(detail, "amb-999")
    assert fallback_astar is not None
    assert fallback_astar["ambulance_id"] == "amb-002"
    assert fallback_dijkstra is not None
    assert select_route_pair(None, "amb-001") == (None, None)


def test_comparison_rows_and_path_formatting() -> None:
    rows = build_comparison_rows(
        _route(algorithm="astar", found=True),
        _route(algorithm="dijkstra", found=False),
    )
    assert len(rows) == 2
    assert rows[0] == {
        "algorithm": "A*",
        "found": "Yes",
        "cost_min": "4.2 min",
        "distance_km": "2.10",
        "explored_nodes": "3",
        "runtime_ms": "0.50 ms",
        "path": "mirpur_1 -> mirpur_10",
    }
    assert rows[1]["algorithm"] == "Dijkstra"
    assert rows[1]["found"] == "No"
    assert rows[1]["cost_min"] == "Unknown"
    assert rows[1]["path"] == "Unknown"
    assert format_path([]) == "Unknown"
    assert format_path(["a", "b"]) == "a -> b"
    assert build_comparison_rows(None, None) == []


def test_routing_overview_uses_only_api_payload_values() -> None:
    ambulances = [
        {"ambulance_id": "amb-001", "status": "available"},
        {"ambulance_id": "amb-002", "status": "busy"},
    ]
    detail = {
        "recommendation": {"selected_ambulance_id": "amb-001"},
        "routes": [
            _route(algorithm="astar", cost=4.2),
            _route(algorithm="dijkstra", cost=4.2, explored=4),
        ],
    }
    overview = build_routing_overview(detail, ambulances)
    assert overview["selected_ambulance_id"] == "amb-001"
    assert overview["selected_ambulance"] == ambulances[0]
    assert overview["path_node_ids"] == ["mirpur_1", "mirpur_10"]
    assert overview["cost_min"] == 4.2
    assert overview["has_routes"] is True
    assert overview["route_not_found"] is False
    assert len(overview["comparison_rows"]) == 2

    empty = build_routing_overview({}, ambulances)
    assert empty["selected_ambulance_id"] is None
    assert empty["selected_ambulance"] is None
    assert empty["has_routes"] is False
    assert empty["path_node_ids"] == []

    not_found_detail = {
        "recommendation": {"selected_ambulance_id": "amb-001"},
        "routes": [
            _route(algorithm="astar", found=False),
            _route(algorithm="dijkstra", found=False),
        ],
    }
    not_found = build_routing_overview(not_found_detail, ambulances)
    assert not_found["route_not_found"] is True
    assert not_found["path_node_ids"] == []
    assert not_found["cost_min"] is None


def test_routing_page_requires_selected_case() -> None:
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = FakeTriageAPI()
    app.run()
    assert not app.exception
    assert app.title[0].value == "Ambulance Routing & Optimization"
    assert any("No case selected" in item.value for item in app.info)


def test_routing_page_renders_routes_and_ambulance_tables() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Estimated route cost (A*)"] == "4.2 min"
    assert metrics["Explored nodes (A*)"] == "3"
    assert any("SYN-ALPHA" in markdown.value for markdown in app.markdown)
    assert any("Synthetic node sequence schematic only" in c.value for c in app.caption)
    assert len(app.dataframe) >= 2


def test_routing_page_handles_no_route_found() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    for route in fake.cases[case_id]["routes"]:
        route["result"] = {
            "found": False,
            "path_node_ids": [],
            "cost_min": None,
            "distance_km": None,
            "explored_nodes": 5,
            "runtime_ms": 0.4,
        }
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert any("no route found" in item.value.lower() for item in app.warning)
    assert any("No route path available" in item.value for item in app.info)


def test_routing_page_handles_missing_routes_and_api_errors() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    fake.cases[case_id]["routes"] = []
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert any("No routing results yet" in item.value for item in app.info)
    assert any("No stored route comparison" in item.value for item in app.info)

    class _FailingAPI(FakeTriageAPI):
        def list_ambulances(self, status: str | None = None) -> dict[str, Any]:
            del status
            raise APIError(
                status_code=503,
                code="service_unavailable",
                message="Orchestrator integration is not configured",
                correlation_id="cid-route",
            )

    failing = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    failing.session_state["api_client"] = _FailingAPI()
    failing.session_state["current_case_id"] = "case-1"
    failing.run()
    assert not failing.exception
    assert any("cid-route" in item.value for item in failing.error)
