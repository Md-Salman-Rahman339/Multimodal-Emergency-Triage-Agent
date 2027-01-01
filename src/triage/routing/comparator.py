"""A* versus Dijkstra comparison service implementing the agent tool protocol."""

from __future__ import annotations

from collections.abc import Callable

from triage.agent.schemas import ComparisonRouteOutput
from triage.routing.astar import astar
from triage.routing.dijkstra import dijkstra
from triage.routing.graph import Graph


class AStarDijkstraComparator:
    """Compute A* and Dijkstra routes for the same origin/destination pair."""

    def __init__(
        self,
        *,
        graph: Graph,
        heuristic: Callable[[str, str], float] | None = None,
    ) -> None:
        self._graph = graph
        self._heuristic = heuristic

    @property
    def graph(self) -> Graph:
        """Return the graph used for route comparison."""
        return self._graph

    def compare(
        self,
        origin_node_id: str,
        destination_node_id: str,
    ) -> ComparisonRouteOutput:
        """Return validated A* and Dijkstra route results for one pair."""
        astar_result = astar(
            self._graph,
            origin_node_id,
            destination_node_id,
            heuristic=self._heuristic,
        )
        dijkstra_result = dijkstra(
            self._graph,
            origin_node_id,
            destination_node_id,
        )
        return ComparisonRouteOutput(
            astar=astar_result,
            dijkstra=dijkstra_result,
        )


__all__ = ["AStarDijkstraComparator"]
