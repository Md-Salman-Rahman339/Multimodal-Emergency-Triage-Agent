"""Tests for the admissible heuristic and deterministic A* search."""

from __future__ import annotations

from pathlib import Path

import pytest

from triage.core.exceptions import TriageValidationError
from triage.routing.astar import astar
from triage.routing.dijkstra import dijkstra
from triage.routing.graph import Edge, Graph, Node
from triage.routing.heuristics import (
    make_haversine_heuristic,
    straight_line_minutes,
)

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


def test_astar_worked_example_matches_dijkstra_optimum() -> None:
    graph = _hand_graph()
    result = astar(graph, "A", "D", heuristic=lambda _source, _target: 0.0)
    reference = dijkstra(graph, "A", "D")
    assert result.found is True
    assert result.cost_min == pytest.approx(reference.cost_min)
    assert result.path_node_ids == ["A", "B", "C", "D"]
    assert result.distance_km == pytest.approx(7.0)
    assert result.explored_nodes == 4
    assert result.runtime_ms >= 0.0


def test_astar_zero_heuristic_matches_dijkstra_on_fixture_graph() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    pairs = [
        ("mirpur_10", "shahbagh"),
        ("mirpur_1", "banani"),
        ("gabtoli", "mirpur_11"),
        ("shyamoli", "dhanmondi_32"),
    ]
    for source, target in pairs:
        astar_result = astar(
            graph,
            source,
            target,
            heuristic=lambda _source, _target: 0.0,
        )
        dijkstra_result = dijkstra(graph, source, target)
        assert astar_result.cost_min == pytest.approx(dijkstra_result.cost_min)
        assert astar_result.path_node_ids[0] == source
        assert astar_result.path_node_ids[-1] == target


def test_haversine_heuristic_is_admissible_on_fixture_graph() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    heuristic = make_haversine_heuristic(graph)
    node_ids = sorted(graph.node_ids())
    checked_pairs = 0
    for index, source in enumerate(node_ids):
        for target in node_ids[index + 1 : index + 8]:
            lower_bound = heuristic(source, target)
            exact = dijkstra(graph, source, target)
            assert lower_bound >= 0.0
            if exact.found:
                assert lower_bound <= (exact.cost_min or 0.0) + 1e-9
                checked_pairs += 1
    assert checked_pairs > 0


def test_astar_default_heuristic_is_optimal_on_fixture_graph() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    pairs = [
        ("mirpur_10", "shahbagh"),
        ("mirpur_1", "banani"),
        ("gabtoli", "mirpur_11"),
        ("west_access_clinic", "mirpur_10"),
    ]
    for source, target in pairs:
        astar_result = astar(graph, source, target)
        dijkstra_result = dijkstra(graph, source, target)
        assert astar_result.found is dijkstra_result.found
        if astar_result.found:
            assert astar_result.cost_min == pytest.approx(dijkstra_result.cost_min)
            assert astar_result.path_node_ids[0] == source
            assert astar_result.path_node_ids[-1] == target


def test_astar_edge_cases_and_invalid_heuristic() -> None:
    graph = _hand_graph()
    same = astar(graph, "A", "A")
    assert same.found is True
    assert same.path_node_ids == ["A"]
    assert same.cost_min == 0.0
    assert same.explored_nodes == 1
    assert astar(graph, "missing", "A").found is False
    assert astar(graph, "A", "missing").explored_nodes == 0

    unreachable = Graph({"A": _node("A"), "B": _node("B")}, [])
    not_found = astar(unreachable, "A", "B")
    assert not_found.found is False
    assert not_found.path_node_ids == []
    assert not_found.cost_min is None
    assert not_found.explored_nodes == 1

    with pytest.raises(TriageValidationError, match="non-negative finite"):
        astar(graph, "A", "D", heuristic=lambda _source, _target: -1.0)
    with pytest.raises(TriageValidationError, match="non-negative finite"):
        astar(graph, "A", "D", heuristic=lambda _source, _target: float("nan"))
    with pytest.raises(TriageValidationError, match="positive and finite"):
        straight_line_minutes(graph, "A", "B", max_speed_kmph=0.0)
    with pytest.raises(TriageValidationError, match="positive and finite"):
        make_haversine_heuristic(graph, max_speed_kmph=-5.0)
    assert straight_line_minutes(graph, "A", "missing") == 0.0
