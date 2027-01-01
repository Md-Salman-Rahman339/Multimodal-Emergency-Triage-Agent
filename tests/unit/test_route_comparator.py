"""Tests for the A*/Dijkstra comparator service and agent tool integration."""

from __future__ import annotations

from pathlib import Path

import pytest

from triage.agent.schemas import ComparisonRouteOutput, ToolName
from triage.agent.tools import ToolRegistry, make_comparison_route_tool
from triage.routing.astar import astar
from triage.routing.comparator import AStarDijkstraComparator
from triage.routing.dijkstra import dijkstra
from triage.routing.graph import Graph

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def test_comparator_returns_matching_astar_and_dijkstra_results() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    comparator = AStarDijkstraComparator(graph=graph)
    output = comparator.compare("mirpur_10", "shahbagh")
    assert isinstance(output, ComparisonRouteOutput)
    assert output.astar.found is True
    assert output.dijkstra.found is True
    assert output.astar.cost_min == pytest.approx(output.dijkstra.cost_min)
    assert output.astar.path_node_ids[0] == "mirpur_10"
    assert output.dijkstra.path_node_ids[-1] == "shahbagh"
    direct_astar = astar(graph, "mirpur_10", "shahbagh")
    assert output.astar.cost_min == pytest.approx(direct_astar.cost_min)
    assert output.astar.path_node_ids == direct_astar.path_node_ids
    assert (
        output.dijkstra.cost_min
        == dijkstra(
            graph,
            "mirpur_10",
            "shahbagh",
        ).cost_min
    )
    assert comparator.graph is graph


def test_comparator_handles_unreachable_and_unknown_nodes() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    comparator = AStarDijkstraComparator(graph=graph)
    unreachable = comparator.compare("mirpur_10", "west_access_clinic")
    assert unreachable.astar.found is False
    assert unreachable.dijkstra.found is False
    unknown = comparator.compare("mirpur_10", "not-a-node")
    assert unknown.astar.found is False
    assert unknown.dijkstra.explored_nodes == 0


def test_comparator_is_registered_as_allowlisted_agent_tool() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    registry = ToolRegistry()
    registry.register(make_comparison_route_tool(AStarDijkstraComparator(graph=graph)))
    assert ToolName.COMPARISON_ROUTE.value in registry.registered_names
    result = registry.run(
        ToolName.COMPARISON_ROUTE,
        {"origin_node_id": "mirpur_10", "destination_node_id": "shahbagh"},
        case_id="case-comparator",
        correlation_id="cid-comparator",
    )
    assert result.ok is True
    assert isinstance(result.output, ComparisonRouteOutput)
    assert result.output.astar.found is True
    assert result.output.dijkstra.found is True
