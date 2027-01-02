"""Deterministic Dijkstra shortest-path baseline for the synthetic road graph.

Uses ``heapq`` with ``(cost, counter, node)`` tie-breaking, lazy duplicate
skipping, early exit on target pop, and returns an explicit not-found
``RouteResult`` without inventing costs or paths.
"""

from __future__ import annotations

import heapq
import itertools
import math
import time

from triage.core.models import RouteResult
from triage.routing.common import elapsed_ms, reconstruct_path
from triage.routing.graph import Graph


def dijkstra(graph: Graph, source: str, target: str) -> RouteResult:
    """Compute the minimum simulated travel-time path from source to target."""
    started_at = time.perf_counter()
    if not graph.has_node(source) or not graph.has_node(target):
        return RouteResult(
            found=False,
            path_node_ids=[],
            explored_nodes=0,
            runtime_ms=elapsed_ms(started_at),
        )
    if source == target:
        return RouteResult(
            found=True,
            path_node_ids=[source],
            cost_min=0.0,
            distance_km=0.0,
            explored_nodes=1,
            runtime_ms=elapsed_ms(started_at),
        )

    counter = itertools.count()
    frontier: list[tuple[float, int, str]] = [(0.0, next(counter), source)]
    best_cost: dict[str, float] = {source: 0.0}
    best_distance: dict[str, float] = {source: 0.0}
    came_from: dict[str, str] = {}
    explored = 0

    while frontier:
        cost, _, current = heapq.heappop(frontier)
        if cost > best_cost.get(current, math.inf):
            continue
        explored += 1
        if current == target:
            path = reconstruct_path(came_from, source, target)
            return RouteResult(
                found=True,
                path_node_ids=path,
                cost_min=best_cost[target],
                distance_km=best_distance[target],
                explored_nodes=explored,
                runtime_ms=elapsed_ms(started_at),
            )
        for edge in graph.neighbors(current):
            candidate_cost = cost + edge.weight_min
            if candidate_cost < best_cost.get(edge.target, math.inf):
                best_cost[edge.target] = candidate_cost
                best_distance[edge.target] = (
                    best_distance.get(current, 0.0) + edge.distance_km
                )
                came_from[edge.target] = current
                heapq.heappush(
                    frontier,
                    (candidate_cost, next(counter), edge.target),
                )

    return RouteResult(
        found=False,
        path_node_ids=[],
        explored_nodes=explored,
        runtime_ms=elapsed_ms(started_at),
    )


__all__ = ["dijkstra"]
