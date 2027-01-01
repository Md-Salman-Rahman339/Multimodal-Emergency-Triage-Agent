"""Deterministic simulated ambulance filtering, routing and selection service."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from triage.core.enums import AmbulanceStatus
from triage.core.models import (
    AmbulanceInfo,
    AmbulanceRecommendation,
    ExcludedResource,
    RouteResult,
)
from triage.routing.astar import astar
from triage.routing.dijkstra import dijkstra
from triage.routing.graph import Graph


class AmbulanceService:
    """Select the lowest-cost eligible simulated ambulance deterministically."""

    def __init__(
        self,
        *,
        graph: Graph,
        ambulances: Sequence[AmbulanceInfo],
        heuristic: Callable[[str, str], float] | None = None,
    ) -> None:
        self._graph = graph
        self._heuristic = heuristic
        self._ambulances = tuple(sorted(ambulances, key=lambda item: item.ambulance_id))

    @property
    def ambulances(self) -> tuple[AmbulanceInfo, ...]:
        """Return all simulated ambulance snapshots sorted by ID."""
        return self._ambulances

    @property
    def catalog(self) -> dict[str, AmbulanceInfo]:
        """Return a mapping suitable for deterministic safety catalog checks."""
        return {ambulance.ambulance_id: ambulance for ambulance in self._ambulances}

    def recommend(self, origin_node_id: str) -> AmbulanceRecommendation:
        """Filter, route and select one simulated ambulance for ``origin_node_id``."""
        if not self._graph.has_node(origin_node_id):
            invalid_origin_excluded = [
                ExcludedResource(
                    resource_id=ambulance.ambulance_id,
                    reason="origin node is not in the road graph",
                )
                for ambulance in self._ambulances
            ]
            return AmbulanceRecommendation(
                selected_ambulance_id=None,
                selected_route=None,
                dijkstra_route=None,
                candidates=[],
                excluded=invalid_origin_excluded,
            )

        candidates: list[str] = []
        excluded: list[ExcludedResource] = []
        best_choice: tuple[float, str, AmbulanceInfo, RouteResult] | None = None

        for ambulance in self._ambulances:
            reason: str | None = None
            if ambulance.status is not AmbulanceStatus.AVAILABLE:
                reason = f"status is {ambulance.status.value}"
            elif ambulance.crew_count <= 0:
                reason = "no crew available"
            elif not self._graph.has_node(ambulance.node_id):
                reason = "ambulance location is not in the road graph"
            if reason is not None:
                excluded.append(
                    ExcludedResource(
                        resource_id=ambulance.ambulance_id,
                        reason=reason,
                    )
                )
                continue

            route = astar(
                self._graph,
                ambulance.node_id,
                origin_node_id,
                heuristic=self._heuristic,
            )
            if not route.found or route.cost_min is None:
                excluded.append(
                    ExcludedResource(
                        resource_id=ambulance.ambulance_id,
                        reason="no route from ambulance location to origin",
                    )
                )
                continue

            candidates.append(ambulance.ambulance_id)
            choice_key = (route.cost_min, ambulance.ambulance_id)
            if best_choice is None or choice_key < (
                best_choice[0],
                best_choice[1],
            ):
                best_choice = (
                    route.cost_min,
                    ambulance.ambulance_id,
                    ambulance,
                    route,
                )

        candidates.sort()
        excluded.sort(key=lambda item: item.resource_id)
        if best_choice is None:
            return AmbulanceRecommendation(
                selected_ambulance_id=None,
                selected_route=None,
                dijkstra_route=None,
                candidates=[],
                excluded=excluded,
            )

        _, selected_id, selected_ambulance, selected_route = best_choice
        dijkstra_route = dijkstra(
            self._graph,
            selected_ambulance.node_id,
            origin_node_id,
        )
        return AmbulanceRecommendation(
            selected_ambulance_id=selected_id,
            selected_route=selected_route,
            dijkstra_route=dijkstra_route,
            candidates=candidates,
            excluded=excluded,
        )


__all__ = ["AmbulanceService"]
