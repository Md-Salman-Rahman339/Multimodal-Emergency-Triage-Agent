"""Tests for the deterministic Dijkstra baseline."""

from __future__ import annotations

from pathlib import Path

import pytest

from triage.routing.dijkstra import dijkstra
from triage.routing.graph import Edge, Graph, Node

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _node(node_id: str, offset: float = 0.0) -> Node:
    return Node(node_id, f"Node {node_id}", "Synthetic", 23.8 + offset, 90.36)


def _hand_graph() -> Graph:
    return Graph(
        {key: _node(key) for key in ("A", "B", "C", "D")},
        [
            Edge("A", "B", 2.0, 2.0),
            Edge("A", "C", 5.0, 5.0),
            Edge("B", "C", 1.0, 1.0),
            Edge("C", "D", 4.0, 4.0),
            Edge("B", "D", 10.0, 10.0),
            Edge("D", "A", 1.0, 1.0),
        ],
    )


def test_dijkstra_worked_example_cost_path_and_explored() -> None:
    result = dijkstra(_hand_graph(), "A", "D")
    assert result.found is True
    assert result.path_node_ids == ["A", "B", "C", "D"]
    assert result.cost_min == pytest.approx(7.0)
    assert result.distance_km == pytest.approx(7.0)
    assert result.explored_nodes == 4
    assert result.runtime_ms >= 0.0


def test_dijkstra_source_equals_target_and_unknown_nodes() -> None:
    graph = _hand_graph()
    same = dijkstra(graph, "A", "A")
    assert same.found is True
    assert same.path_node_ids == ["A"]
    assert same.cost_min == 0.0
    assert same.distance_km == 0.0
    assert same.explored_nodes == 1
    assert dijkstra(graph, "A", "missing").found is False
    assert dijkstra(graph, "missing", "A").explored_nodes == 0


def test_dijkstra_unreachable_returns_explicit_not_found() -> None:
    graph = Graph({"A": _node("A"), "B": _node("B")}, [])
    result = dijkstra(graph, "A", "B")
    assert result.found is False
    assert result.path_node_ids == []
    assert result.cost_min is None
    assert result.distance_km is None
    assert result.explored_nodes == 1


def test_dijkstra_tie_breaks_deterministically_by_target_order() -> None:
    nodes = {key: _node(key) for key in ("A", "B", "C", "D")}
    graph = Graph(
        nodes,
        [
            Edge("A", "B", 1.0, 1.0),
            Edge("A", "C", 1.0, 1.0),
            Edge("B", "D", 1.0, 1.0),
            Edge("C", "D", 1.0, 1.0),
        ],
    )
    first = dijkstra(graph, "A", "D")
    second = dijkstra(graph, "A", "D")
    assert first.path_node_ids == second.path_node_ids == ["A", "B", "D"]
    assert first.cost_min == pytest.approx(2.0)


def test_dijkstra_fixture_graph_route_cost_matches_edge_weights() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    result = dijkstra(graph, "mirpur_10", "shahbagh")
    assert result.found is True
    assert result.path_node_ids[0] == "mirpur_10"
    assert result.path_node_ids[-1] == "shahbagh"
    cost = 0.0
    distance = 0.0
    for source, target in zip(
        result.path_node_ids[:-1],
        result.path_node_ids[1:],
        strict=True,
    ):
        edge = next(edge for edge in graph.neighbors(source) if edge.target == target)
        cost += edge.weight_min
        distance += edge.distance_km
    assert result.cost_min == pytest.approx(cost)
    assert result.distance_km == pytest.approx(distance)
    assert result.explored_nodes > 0
    assert result.runtime_ms >= 0.0
