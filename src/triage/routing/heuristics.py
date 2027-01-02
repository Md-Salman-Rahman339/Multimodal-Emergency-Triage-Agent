"""Admissible heuristic functions for synthetic road-graph A* search.

The heuristic converts straight-line haversine distance to a lower-bound travel
time using the synthetic fixture's maximum possible speed. Fixture edge travel
times are constructed to be at least ``straight_line_distance / 40 km/h``, which
makes the heuristic admissible and consistent on the provided graph.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from triage.core.exceptions import TriageValidationError
from triage.routing.graph import Graph, haversine_km

MAX_SYNTHETIC_SPEED_KMPH = 40.0


def straight_line_minutes(
    graph: Graph,
    source: str,
    target: str,
    *,
    max_speed_kmph: float = MAX_SYNTHETIC_SPEED_KMPH,
) -> float:
    """Return an admissible straight-line travel-time lower bound in minutes."""
    if not math.isfinite(max_speed_kmph) or max_speed_kmph <= 0.0:
        raise TriageValidationError("max_speed_kmph must be positive and finite")
    if not graph.has_node(source) or not graph.has_node(target):
        return 0.0
    if source == target:
        return 0.0
    source_node = graph.node(source)
    target_node = graph.node(target)
    distance_km = haversine_km(
        source_node.latitude,
        source_node.longitude,
        target_node.latitude,
        target_node.longitude,
    )
    return (distance_km / max_speed_kmph) * 60.0


def make_haversine_heuristic(
    graph: Graph,
    *,
    max_speed_kmph: float = MAX_SYNTHETIC_SPEED_KMPH,
) -> Callable[[str, str], float]:
    """Build a cached admissible heuristic callable for ``graph``."""
    if not math.isfinite(max_speed_kmph) or max_speed_kmph <= 0.0:
        raise TriageValidationError("max_speed_kmph must be positive and finite")
    coordinates = {
        node_id: (node.latitude, node.longitude)
        for node_id, node in ((nid, graph.node(nid)) for nid in graph.node_ids())
    }

    def heuristic(node_id: str, target_id: str) -> float:
        source_coords = coordinates.get(node_id)
        target_coords = coordinates.get(target_id)
        if source_coords is None or target_coords is None or node_id == target_id:
            return 0.0
        distance_km = haversine_km(
            source_coords[0],
            source_coords[1],
            target_coords[0],
            target_coords[1],
        )
        return (distance_km / max_speed_kmph) * 60.0

    return heuristic


__all__ = [
    "MAX_SYNTHETIC_SPEED_KMPH",
    "make_haversine_heuristic",
    "straight_line_minutes",
]
