"""Tests for the validated synthetic road graph model and loaders."""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from triage.core.exceptions import TriageValidationError
from triage.routing.graph import Edge, Graph, Node, haversine_km
from triage.storage.seed import seed_database

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _nodes() -> dict[str, Node]:
    return {
        "a": Node("a", "Node A", "Area", 23.80, 90.36),
        "b": Node("b", "Node B", "Area", 23.81, 90.37),
        "c": Node("c", "Node C", "Area", 23.82, 90.38),
    }


def test_fixture_graph_loads_expected_scale_and_bidirectional_edges() -> None:
    graph = Graph.from_data_dir(DATA_DIR)
    assert graph.node_count == 36
    assert graph.edge_count == 135
    assert graph.has_node("mirpur_10")
    assert graph.has_node("west_access_clinic")
    assert graph.neighbors("west_access_clinic")
    assert all(
        edge.source == "west_access_clinic"
        for edge in graph.neighbors("west_access_clinic")
    )
    assert not any(
        edge.target == "west_access_clinic"
        for node_id in graph.node_ids()
        for edge in graph.neighbors(node_id)
    )
    assert graph.node("mirpur_10").name == "Mirpur 10 Circle"
    assert graph.neighbors("unknown-node") == ()
    with pytest.raises(TriageValidationError):
        graph.node("unknown-node")
    graph.validate()


def test_sqlite_loader_matches_csv_graph_after_seeding(tmp_path: Path) -> None:
    db_path = tmp_path / "graph.sqlite3"
    seed_database(db_path, DATA_DIR)
    from_sqlite = Graph.from_sqlite(db_path)
    from_csv = Graph.from_data_dir(DATA_DIR)
    assert from_sqlite.node_ids() == from_csv.node_ids()
    assert from_sqlite.edge_count == from_csv.edge_count
    for node_id in sorted(from_csv.node_ids()):
        assert from_sqlite.neighbors(node_id) == from_csv.neighbors(node_id)
        assert from_sqlite.node(node_id) == from_csv.node(node_id)


def test_graph_validation_rejects_invalid_edges() -> None:
    nodes = _nodes()
    with pytest.raises(TriageValidationError, match="at least one node"):
        Graph({}, [])
    with pytest.raises(TriageValidationError, match="Self-loop"):
        Graph(nodes, [Edge("a", "a", 1.0, 1.0)])
    with pytest.raises(TriageValidationError, match="not a known node"):
        Graph(nodes, [Edge("a", "missing", 1.0, 1.0)])
    with pytest.raises(TriageValidationError, match="positive"):
        Graph(nodes, [Edge("a", "b", 0.0, 1.0)])
    with pytest.raises(TriageValidationError, match="positive"):
        Graph(nodes, [Edge("a", "b", 1.0, -1.0)])
    with pytest.raises(TriageValidationError, match="positive"):
        Graph(nodes, [Edge("a", "b", math.nan, 1.0)])
    with pytest.raises(TriageValidationError, match="Duplicate directed edge"):
        Graph(
            nodes,
            [Edge("a", "b", 1.0, 1.0), Edge("a", "b", 2.0, 2.0)],
        )


def test_neighbors_are_sorted_and_csv_expands_bidirectional_edges(
    tmp_path: Path,
) -> None:
    nodes_path = tmp_path / "nodes.csv"
    edges_path = tmp_path / "edges.csv"
    nodes_path.write_text(
        "node_id,name,area,latitude,longitude\n"
        "a,Node A,Area,23.80,90.36\n"
        "b,Node B,Area,23.81,90.37\n"
        "c,Node C,Area,23.82,90.38\n",
        encoding="utf-8",
    )
    edges_path.write_text(
        "source_node_id,target_node_id,distance_km,travel_time_min,"
        "bidirectional,street_name\n"
        "a,c,1.5,3.0,1,AC Road\n"
        "a,b,1.2,2.0,1,AB Road\n"
        "b,c,1.0,2.0,0,One Way\n",
        encoding="utf-8",
    )
    graph = Graph.from_csv(nodes_path, edges_path)
    assert [edge.target for edge in graph.neighbors("a")] == ["b", "c"]
    assert [edge.target for edge in graph.neighbors("c")] == ["a"]
    assert [edge.target for edge in graph.neighbors("b")] == ["a", "c"]
    assert graph.edge_count == 5


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ("a,b,1.0,2.0,maybe,Road\n", "Invalid boolean flag"),
        ("a,b,-1.0,2.0,1,Road\n", "must be positive"),
        ("a,missing,1.0,2.0,1,Road\n", "not a known node"),
    ],
)
def test_csv_loader_rejects_malformed_edges(
    tmp_path: Path,
    extra: str,
    message: str,
) -> None:
    nodes_path = tmp_path / "nodes.csv"
    edges_path = tmp_path / "edges.csv"
    nodes_path.write_text(
        "node_id,name,area,latitude,longitude\n"
        "a,Node A,Area,23.80,90.36\n"
        "b,Node B,Area,23.81,90.37\n",
        encoding="utf-8",
    )
    edges_path.write_text(
        "source_node_id,target_node_id,distance_km,travel_time_min,"
        "bidirectional,street_name\n" + extra,
        encoding="utf-8",
    )
    with pytest.raises(TriageValidationError, match=message):
        Graph.from_csv(nodes_path, edges_path)


def test_haversine_distance_is_metric_and_zero_for_same_point() -> None:
    assert haversine_km(23.8, 90.36, 23.8, 90.36) == 0.0
    one_degree = haversine_km(0.0, 0.0, 1.0, 0.0)
    assert 111.0 < one_degree < 111.5
    assert haversine_km(23.8, 90.36, 23.81, 90.37) == pytest.approx(
        haversine_km(23.81, 90.37, 23.8, 90.36)
    )
