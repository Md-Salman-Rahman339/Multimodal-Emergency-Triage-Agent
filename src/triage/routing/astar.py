"""Deterministic A* shortest-path search for the synthetic road graph.

Orders the frontier by ``f(n) = g(n) + h(n)`` with deterministic tie-breaking,
allows reopening when a better ``g`` is found, and returns an explicit not-found
``RouteResult`` when the target is unreachable.
"""

from __future__ import annotations

import heapq
import itertools
import math
import time
from collections.abc import Callable

from triage.core.exceptions import TriageValidationError
from triage.core.models import RouteResult
from triage.routing.common import elapsed_ms, reconstruct_path
from triage.routing.graph import Graph
from triage.routing.heuristics import make_haversine_heuristic


def _checked_heuristic(
    heuristic: Callable[[str, str], float],
    node_id: str,
    target: str,
) -> float:
    value = float(heuristic(node_id, target))
    if not math.isfinite(value) or value < 0.0:
        raise TriageValidationError(
            "A* heuristic must return non-negative finite minutes"
        )
    return value


def astar(
    graph: Graph,
    source: str,
    target: str,
    heuristic: Callable[[str, str], float] | None = None,
) -> RouteResult:
    """Compute the minimum simulated travel-time path using A* search."""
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
    heuristic_fn = heuristic or make_haversine_heuristic(graph)
    counter = itertools.count()

    frontier: list[tuple[float, int, float, str]] = [
        (
            _checked_heuristic(heuristic_fn, source, target),
            next(counter),
            0.0,
            source,
        )
    ]
    best_cost: dict[str, float] = {source: 0.0}
    best_distance: dict[str, float] = {source: 0.0}
    came_from: dict[str, str] = {}
    explored = 0

    while frontier:
        _, _, cost, current = heapq.heappop(frontier)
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
                heuristic_value = _checked_heuristic(
                    heuristic_fn,
                    edge.target,
                    target,
                )
                heapq.heappush(
                    frontier,
                    (
                        candidate_cost + heuristic_value,
                        next(counter),
                        candidate_cost,
                        edge.target,
                    ),
                )

    return RouteResult(
        found=False,
        path_node_ids=[],
        explored_nodes=explored,
        runtime_ms=elapsed_ms(started_at),
    )


__all__ = ["astar"]
