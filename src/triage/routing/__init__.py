"""Simulated road graph routing interfaces."""

from __future__ import annotations

from triage.routing.astar import astar
from triage.routing.comparator import AStarDijkstraComparator
from triage.routing.dijkstra import dijkstra
from triage.routing.graph import Edge, Graph, Node, haversine_km
from triage.routing.heuristics import (
    MAX_SYNTHETIC_SPEED_KMPH,
    make_haversine_heuristic,
    straight_line_minutes,
)

__all__ = [
    "AStarDijkstraComparator",
    "Edge",
    "Graph",
    "MAX_SYNTHETIC_SPEED_KMPH",
    "Node",
    "astar",
    "dijkstra",
    "haversine_km",
    "make_haversine_heuristic",
    "straight_line_minutes",
]
