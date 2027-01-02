"""Pure display helpers for the Ambulance Routing and Optimization page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.utils.formatting import (
    UNKNOWN_LABEL,
    display_unknown,
    format_algorithm,
    format_ambulance_status,
    format_duration_ms,
    format_minutes,
    format_number,
)


def _route_result(route: Mapping[str, Any] | None) -> dict[str, Any]:
    if not isinstance(route, Mapping):
        return {}
    result = route.get("result")
    return dict(result) if isinstance(result, Mapping) else {}


def _route_path(result: Mapping[str, Any]) -> list[str]:
    raw_path = result.get("path_node_ids")
    if not isinstance(raw_path, list):
        return []
    return [str(node_id) for node_id in raw_path if str(node_id).strip()]


def format_path(path_node_ids: Sequence[str] | None) -> str:
    """Format a route node path as a readable arrow-separated chain."""
    if not path_node_ids:
        return UNKNOWN_LABEL
    return " -> ".join(str(node_id) for node_id in path_node_ids)


def build_ambulance_rows(
    ambulances: Sequence[Mapping[str, Any]],
    selected_ambulance_id: str | None = None,
) -> list[dict[str, Any]]:
    """Build display rows for all simulated ambulances including unavailable."""
    rows: list[dict[str, Any]] = []
    for ambulance in ambulances:
        if not isinstance(ambulance, Mapping):
            continue
        ambulance_id = ambulance.get("ambulance_id")
        if not isinstance(ambulance_id, str) or not ambulance_id.strip():
            continue
        equipment = ambulance.get("equipment")
        equipment_text = (
            ", ".join(str(item) for item in equipment)
            if isinstance(equipment, list) and equipment
            else "None reported"
        )
        rows.append(
            {
                "selected": (
                    "Selected by backend"
                    if selected_ambulance_id == ambulance_id
                    else ""
                ),
                "ambulance_id": ambulance_id,
                "call_sign": display_unknown(ambulance.get("call_sign")),
                "status": format_ambulance_status(ambulance.get("status")),
                "node_id": display_unknown(ambulance.get("node_id")),
                "vehicle_type": display_unknown(ambulance.get("vehicle_type")),
                "crew_count": display_unknown(ambulance.get("crew_count")),
                "speed_kmph": display_unknown(ambulance.get("speed_kmph")),
                "fuel_pct": display_unknown(ambulance.get("fuel_pct")),
                "equipment": equipment_text,
            }
        )
    return rows


def find_selected_ambulance(
    ambulances: Sequence[Mapping[str, Any]],
    selected_ambulance_id: str | None,
) -> dict[str, Any] | None:
    """Find the backend-selected ambulance record in the API listing."""
    if not selected_ambulance_id:
        return None
    for ambulance in ambulances:
        if (
            isinstance(ambulance, Mapping)
            and ambulance.get("ambulance_id") == selected_ambulance_id
        ):
            return dict(ambulance)
    return None


def select_route_pair(
    case_detail: Mapping[str, Any] | None,
    selected_ambulance_id: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Select stored A* and Dijkstra routes, preferring the selected unit."""
    if not isinstance(case_detail, Mapping):
        return None, None
    routes = case_detail.get("routes")
    if not isinstance(routes, list):
        return None, None
    valid_routes = [route for route in routes if isinstance(route, Mapping)]
    if selected_ambulance_id:
        matching = [
            route
            for route in valid_routes
            if route.get("ambulance_id") in {selected_ambulance_id, None}
        ]
        if matching:
            valid_routes = matching
    astar_routes = [
        dict(route) for route in valid_routes if route.get("algorithm") == "astar"
    ]
    dijkstra_routes = [
        dict(route) for route in valid_routes if route.get("algorithm") == "dijkstra"
    ]
    astar = astar_routes[-1] if astar_routes else None
    dijkstra = dijkstra_routes[-1] if dijkstra_routes else None
    return astar, dijkstra


def build_comparison_rows(
    astar: Mapping[str, Any] | None,
    dijkstra: Mapping[str, Any] | None,
) -> list[dict[str, Any]]:
    """Build A* versus Dijkstra comparison rows from stored route results."""
    rows: list[dict[str, Any]] = []
    for route in (astar, dijkstra):
        if not isinstance(route, Mapping):
            continue
        result = _route_result(route)
        found = bool(result.get("found"))
        path = _route_path(result)
        rows.append(
            {
                "algorithm": format_algorithm(route.get("algorithm")),
                "found": "Yes" if found else "No",
                "cost_min": (
                    format_minutes(result.get("cost_min")) if found else UNKNOWN_LABEL
                ),
                "distance_km": (
                    format_number(result.get("distance_km"), digits=2)
                    if found
                    else UNKNOWN_LABEL
                ),
                "explored_nodes": display_unknown(result.get("explored_nodes")),
                "runtime_ms": format_duration_ms(result.get("runtime_ms")),
                "path": format_path(path),
            }
        )
    return rows


def build_routing_overview(
    case_detail: Mapping[str, Any] | None,
    ambulances: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Assemble all routing page display values from API payloads only."""
    recommendation = (
        case_detail.get("recommendation") if isinstance(case_detail, Mapping) else None
    )
    recommendation_dict = (
        dict(recommendation) if isinstance(recommendation, Mapping) else {}
    )
    selected_id_raw = recommendation_dict.get("selected_ambulance_id")
    selected_id = (
        selected_id_raw.strip()
        if isinstance(selected_id_raw, str) and selected_id_raw.strip()
        else None
    )
    astar, dijkstra = select_route_pair(case_detail, selected_id)
    astar_result = _route_result(astar)
    astar_found = bool(astar_result.get("found")) if astar is not None else False
    path_node_ids = _route_path(astar_result) if astar_found else []
    cost_min = astar_result.get("cost_min") if astar_found else None
    return {
        "selected_ambulance_id": selected_id,
        "selected_ambulance": find_selected_ambulance(ambulances, selected_id),
        "ambulance_rows": build_ambulance_rows(ambulances, selected_id),
        "astar": astar,
        "dijkstra": dijkstra,
        "comparison_rows": build_comparison_rows(astar, dijkstra),
        "path_node_ids": path_node_ids,
        "cost_min": cost_min if isinstance(cost_min, (int, float)) else None,
        "distance_km": astar_result.get("distance_km") if astar_found else None,
        "explored_nodes": (astar_result.get("explored_nodes") if astar_found else None),
        "runtime_ms": astar_result.get("runtime_ms") if astar_found else None,
        "has_routes": astar is not None or dijkstra is not None,
        "route_not_found": astar is not None and not astar_found,
    }


__all__ = [
    "build_ambulance_rows",
    "build_comparison_rows",
    "build_routing_overview",
    "find_selected_ambulance",
    "format_path",
    "select_route_pair",
]
