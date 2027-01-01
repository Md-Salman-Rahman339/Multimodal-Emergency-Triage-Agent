"""Validated synthetic road graph model with CSV and SQLite loaders."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

from triage.core.exceptions import TriageValidationError
from triage.storage.db import connect

_NODE_COLUMNS = ("node_id", "name", "area", "latitude", "longitude")
_EDGE_COLUMNS = (
    "source_node_id",
    "target_node_id",
    "distance_km",
    "travel_time_min",
    "bidirectional",
    "street_name",
)


def _parse_bool_flag(raw: object) -> bool:
    value = str(raw).strip().lower()
    if value in {"1", "true", "yes", "y", "t"}:
        return True
    if value in {"0", "false", "no", "n", "f"}:
        return False
    raise TriageValidationError(f"Invalid boolean flag: {raw!r}")


@dataclass(frozen=True)
class Node:
    """One synthetic road network node with approximate coordinates."""

    node_id: str
    name: str
    area: str
    latitude: float
    longitude: float


@dataclass(frozen=True)
class Edge:
    """One directed edge in the synthetic road graph."""

    source: str
    target: str
    weight_min: float
    distance_km: float
    street_name: str | None = None


def haversine_km(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    """Return great-circle distance in kilometres between two WGS84 points."""
    earth_radius_km = 6371.0088
    phi_a = math.radians(latitude_a)
    phi_b = math.radians(latitude_b)
    delta_phi = math.radians(latitude_b - latitude_a)
    delta_lambda = math.radians(longitude_b - longitude_a)
    haversine = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(delta_lambda / 2.0) ** 2
    )
    return (
        2.0
        * earth_radius_km
        * math.atan2(
            math.sqrt(haversine),
            math.sqrt(1.0 - haversine),
        )
    )


class Graph:
    """Immutable directed weighted graph with validated synthetic road data."""

    def __init__(
        self,
        nodes: dict[str, Node],
        edges: list[Edge],
    ) -> None:
        if not nodes:
            raise TriageValidationError("Road graph must contain at least one node")
        adjacency: dict[str, list[Edge]] = {node_id: [] for node_id in nodes}
        seen_edges: set[tuple[str, str]] = set()
        for edge in edges:
            _validate_edge(edge, nodes)
            key = (edge.source, edge.target)
            if key in seen_edges:
                raise TriageValidationError(
                    f"Duplicate directed edge {edge.source!r} -> {edge.target!r}"
                )
            seen_edges.add(key)
            adjacency[edge.source].append(edge)
        for source in adjacency:
            adjacency[source].sort(key=lambda item: (item.target, item.weight_min))
        self._nodes = dict(nodes)
        self._adjacency = {key: tuple(value) for key, value in adjacency.items()}
        self._edge_count = len(seen_edges)

    @classmethod
    def from_csv(cls, nodes_path: Path, edges_path: Path) -> Graph:
        """Load and validate a graph from node and edge CSV files."""
        if not nodes_path.is_file():
            raise TriageValidationError(f"Missing graph nodes file: {nodes_path}")
        if not edges_path.is_file():
            raise TriageValidationError(f"Missing graph edges file: {edges_path}")
        nodes: dict[str, Node] = {}
        with nodes_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise TriageValidationError(f"{nodes_path}: missing header row")
            missing = [col for col in _NODE_COLUMNS if col not in reader.fieldnames]
            if missing:
                raise TriageValidationError(
                    f"{nodes_path}: missing column(s): {', '.join(missing)}"
                )
            for line_number, row in enumerate(reader, start=2):
                if not any((value or "").strip() for value in row.values()):
                    continue
                node_id = (row.get("node_id") or "").strip()
                if not node_id:
                    raise TriageValidationError(
                        f"{nodes_path}:{line_number}: node_id must not be empty"
                    )
                if node_id in nodes:
                    raise TriageValidationError(
                        f"{nodes_path}:{line_number}: duplicate node_id {node_id!r}"
                    )
                latitude = _parse_coordinate(
                    row.get("latitude"),
                    "latitude",
                    -90.0,
                    90.0,
                    nodes_path,
                    line_number,
                )
                longitude = _parse_coordinate(
                    row.get("longitude"),
                    "longitude",
                    -180.0,
                    180.0,
                    nodes_path,
                    line_number,
                )
                name = (row.get("name") or "").strip()
                area = (row.get("area") or "").strip()
                if not name or not area:
                    raise TriageValidationError(
                        f"{nodes_path}:{line_number}: node name and area are required"
                    )
                nodes[node_id] = Node(
                    node_id=node_id,
                    name=name,
                    area=area,
                    latitude=latitude,
                    longitude=longitude,
                )

        edges: list[Edge] = []
        with edges_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise TriageValidationError(f"{edges_path}: missing header row")
            missing = [col for col in _EDGE_COLUMNS if col not in reader.fieldnames]
            if missing:
                raise TriageValidationError(
                    f"{edges_path}: missing column(s): {', '.join(missing)}"
                )
            for line_number, row in enumerate(reader, start=2):
                if not any((value or "").strip() for value in row.values()):
                    continue
                source = (row.get("source_node_id") or "").strip()
                target = (row.get("target_node_id") or "").strip()
                distance_km = _parse_positive_float(
                    row.get("distance_km"), "distance_km", edges_path, line_number
                )
                travel_time_min = _parse_positive_float(
                    row.get("travel_time_min"),
                    "travel_time_min",
                    edges_path,
                    line_number,
                )
                bidirectional = _parse_bool_flag(row.get("bidirectional"))
                street_name = (row.get("street_name") or "").strip() or None
                edges.append(
                    Edge(
                        source=source,
                        target=target,
                        weight_min=travel_time_min,
                        distance_km=distance_km,
                        street_name=street_name,
                    )
                )
                if bidirectional:
                    edges.append(
                        Edge(
                            source=target,
                            target=source,
                            weight_min=travel_time_min,
                            distance_km=distance_km,
                            street_name=street_name,
                        )
                    )
        return cls(nodes, edges)

    @classmethod
    def from_data_dir(cls, data_dir: Path) -> Graph:
        """Load a graph from ``<data_dir>/graph/{nodes,edges}.csv``."""
        graph_dir = data_dir / "graph"
        return cls.from_csv(graph_dir / "nodes.csv", graph_dir / "edges.csv")

    @classmethod
    def from_sqlite(cls, db_path: str | Path) -> Graph:
        """Load a graph from seeded ``road_nodes`` and ``road_edges`` tables."""
        connection = connect(db_path)
        try:
            node_rows = connection.execute(
                "SELECT node_id, name, area, latitude, longitude "
                "FROM road_nodes ORDER BY node_id ASC"
            ).fetchall()
            edge_rows = connection.execute(
                "SELECT source_node_id, target_node_id, distance_km, "
                "travel_time_min, bidirectional, street_name "
                "FROM road_edges ORDER BY edge_id ASC"
            ).fetchall()
        finally:
            connection.close()
        if not node_rows:
            raise TriageValidationError("SQLite road graph has no nodes")
        nodes: dict[str, Node] = {}
        for row in node_rows:
            node_id = str(row["node_id"]).strip()
            nodes[node_id] = Node(
                node_id=node_id,
                name=str(row["name"]).strip(),
                area=str(row["area"]).strip(),
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
            )
        edges: list[Edge] = []
        for row in edge_rows:
            source = str(row["source_node_id"]).strip()
            target = str(row["target_node_id"]).strip()
            edge = Edge(
                source=source,
                target=target,
                weight_min=float(row["travel_time_min"]),
                distance_km=float(row["distance_km"]),
                street_name=(
                    str(row["street_name"]).strip()
                    if row["street_name"] is not None
                    and str(row["street_name"]).strip()
                    else None
                ),
            )
            edges.append(edge)
            if bool(row["bidirectional"]):
                edges.append(
                    Edge(
                        source=target,
                        target=source,
                        weight_min=edge.weight_min,
                        distance_km=edge.distance_km,
                        street_name=edge.street_name,
                    )
                )
        return cls(nodes, edges)

    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        return self._edge_count

    def node_ids(self) -> frozenset[str]:
        """Return all node IDs in the graph."""
        return frozenset(self._nodes)

    def has_node(self, node_id: str) -> bool:
        return node_id in self._nodes

    def node(self, node_id: str) -> Node:
        """Return a node or raise a validation error for unknown IDs."""
        try:
            return self._nodes[node_id]
        except KeyError as exc:
            raise TriageValidationError(f"Unknown graph node: {node_id!r}") from exc

    def neighbors(self, node_id: str) -> tuple[Edge, ...]:
        """Return outgoing edges sorted deterministically by target node ID."""
        return self._adjacency.get(node_id, ())

    def validate(self) -> None:
        """Re-validate all nodes/edges; raises on any inconsistency."""
        if not self._nodes:
            raise TriageValidationError("Road graph must contain at least one node")
        for edges in self._adjacency.values():
            for edge in edges:
                _validate_edge(edge, self._nodes)


def _validate_edge(edge: Edge, nodes: dict[str, Node]) -> None:
    if edge.source == edge.target:
        raise TriageValidationError(f"Self-loop edges are not allowed: {edge.source!r}")
    if edge.source not in nodes:
        raise TriageValidationError(f"Edge source is not a known node: {edge.source!r}")
    if edge.target not in nodes:
        raise TriageValidationError(f"Edge target is not a known node: {edge.target!r}")
    if not math.isfinite(edge.weight_min) or edge.weight_min <= 0.0:
        raise TriageValidationError(
            f"Edge weight must be positive and finite: {edge.weight_min!r}"
        )
    if not math.isfinite(edge.distance_km) or edge.distance_km <= 0.0:
        raise TriageValidationError(
            f"Edge distance must be positive and finite: {edge.distance_km!r}"
        )


def _parse_coordinate(
    raw: object,
    column: str,
    minimum: float,
    maximum: float,
    path: Path,
    line_number: int,
) -> float:
    try:
        value = float(str(raw).strip())
    except ValueError as exc:
        raise TriageValidationError(
            f"{path}:{line_number}: column '{column}' must be a number"
        ) from exc
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise TriageValidationError(
            f"{path}:{line_number}: column '{column}' is out of range"
        )
    return value


def _parse_positive_float(
    raw: object,
    column: str,
    path: Path,
    line_number: int,
) -> float:
    try:
        value = float(str(raw).strip())
    except ValueError as exc:
        raise TriageValidationError(
            f"{path}:{line_number}: column '{column}' must be a number"
        ) from exc
    if not math.isfinite(value) or value <= 0.0:
        raise TriageValidationError(
            f"{path}:{line_number}: column '{column}' must be positive"
        )
    return value


__all__ = [
    "Edge",
    "Graph",
    "Node",
    "haversine_km",
]
