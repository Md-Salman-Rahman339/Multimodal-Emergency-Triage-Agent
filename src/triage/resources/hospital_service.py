"""Deterministic simulated hospital eligibility, routing and ranking service."""

from __future__ import annotations

from collections.abc import Callable, Collection, Sequence

from triage.core.enums import HospitalStatus
from triage.core.models import (
    ExcludedResource,
    HospitalCandidate,
    HospitalInfo,
    HospitalRecommendation,
    RouteResult,
)
from triage.routing.astar import astar
from triage.routing.graph import Graph


class HospitalService:
    """Filter and rank simulated hospitals using deterministic rules and routes."""

    def __init__(
        self,
        *,
        graph: Graph,
        hospitals: Sequence[HospitalInfo],
        heuristic: Callable[[str, str], float] | None = None,
    ) -> None:
        self._graph = graph
        self._heuristic = heuristic
        self._hospitals = tuple(sorted(hospitals, key=lambda item: item.hospital_id))

    @property
    def hospitals(self) -> tuple[HospitalInfo, ...]:
        """Return all simulated hospital snapshots sorted by ID."""
        return self._hospitals

    @property
    def catalog(self) -> dict[str, HospitalInfo]:
        """Return a mapping suitable for deterministic safety catalog checks."""
        return {hospital.hospital_id: hospital for hospital in self._hospitals}

    @staticmethod
    def _eligibility_reason(
        hospital: HospitalInfo,
        required_facilities: Collection[str],
    ) -> str | None:
        if hospital.status is not HospitalStatus.OPEN:
            return f"hospital status is {hospital.status.value}"
        if not hospital.ed_active:
            return "emergency department is not active"
        if hospital.capacity <= 0:
            return "hospital has no emergency capacity"
        if hospital.ed_beds_free <= 0:
            return "no free emergency beds"
        missing = sorted(
            facility
            for facility in required_facilities
            if hospital.facilities.get(facility) is not True
        )
        if missing:
            return f"missing required facilities: {', '.join(missing)}"
        return None

    def recommend(
        self,
        origin_node_id: str,
        required_facilities: frozenset[str],
    ) -> HospitalRecommendation:
        """Return ranked eligible hospitals and explicit exclusions."""
        required = tuple(sorted(set(required_facilities)))
        if not self._graph.has_node(origin_node_id):
            invalid_origin_excluded = [
                ExcludedResource(
                    resource_id=hospital.hospital_id,
                    reason="origin node is not in the road graph",
                )
                for hospital in self._hospitals
            ]
            return HospitalRecommendation(
                required_facilities=list(required),
                ranked=[],
                excluded=invalid_origin_excluded,
            )

        eligible: list[tuple[float, str, HospitalInfo, RouteResult]] = []
        excluded: list[ExcludedResource] = []
        for hospital in self._hospitals:
            reason = self._eligibility_reason(hospital, required)
            if reason is None and not self._graph.has_node(hospital.node_id):
                reason = "hospital location is not in the road graph"
            if reason is not None:
                excluded.append(
                    ExcludedResource(
                        resource_id=hospital.hospital_id,
                        reason=reason,
                    )
                )
                continue
            route = astar(
                self._graph,
                origin_node_id,
                hospital.node_id,
                heuristic=self._heuristic,
            )
            if not route.found or route.cost_min is None:
                excluded.append(
                    ExcludedResource(
                        resource_id=hospital.hospital_id,
                        reason="no route from origin to hospital",
                    )
                )
                continue
            eligible.append(
                (
                    route.cost_min,
                    hospital.hospital_id,
                    hospital,
                    route,
                )
            )

        eligible.sort(key=lambda item: (item[0], item[1]))
        ranked = [
            HospitalCandidate(
                hospital_id=hospital.hospital_id,
                name=hospital.name,
                rank=index,
                estimated_cost_min=cost,
                route=route,
                reasons=[
                    "open",
                    "emergency department active",
                    "free emergency beds available",
                    "required facilities available",
                    "route reachable",
                ],
            )
            for index, (cost, _, hospital, route) in enumerate(eligible, start=1)
        ]
        excluded.sort(key=lambda item: item.resource_id)
        return HospitalRecommendation(
            required_facilities=list(required),
            ranked=ranked,
            excluded=excluded,
        )


__all__ = ["HospitalService"]
