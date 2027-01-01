"""Ambulance Routing and Optimization page."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
while str(ROOT_DIR) in sys.path:
    sys.path.remove(str(ROOT_DIR))
sys.path.insert(0, str(ROOT_DIR))
_existing_app_module = sys.modules.get("app")
if _existing_app_module is not None and not hasattr(_existing_app_module, "__path__"):
    del sys.modules["app"]

import streamlit as st  # noqa: E402
from app.components.banner import (  # noqa: E402
    loading_state,
    render_api_error,
    render_empty_state,
    render_page_header,
)
from app.components.cards import (  # noqa: E402
    render_key_value,
    render_metric_row,
)
from app.components.map_view import render_route_map  # noqa: E402
from app.components.tables import render_data_table  # noqa: E402
from app.utils.clients import APIError  # noqa: E402
from app.utils.formatting import (  # noqa: E402
    UNKNOWN_LABEL,
    display_unknown,
    format_ambulance_status,
    format_duration_ms,
    format_minutes,
    format_number,
)
from app.utils.page_context import (  # noqa: E402
    initialize_page_context,
    selected_case_id,
    sync_case_detail,
)
from app.utils.routing_views import build_routing_overview  # noqa: E402
from app.utils.runtime import get_api_client  # noqa: E402
from app.utils.session import clear_current_case  # noqa: E402


def _format_km(value: object) -> str:
    rendered = format_number(value, digits=2)
    if rendered == UNKNOWN_LABEL:
        return UNKNOWN_LABEL
    return f"{rendered} km"


def main() -> None:
    initialize_page_context()
    render_page_header(
        "Ambulance Routing & Optimization",
        "Simulated ambulance availability and stored A*/Dijkstra route results "
        "returned by the backend. Maps are synthetic node schematics only.",
    )
    case_id = selected_case_id()
    if not case_id:
        render_empty_state(
            "No case selected",
            "Create or select a case first. Routing results appear after the "
            "backend recommendation is computed for that case.",
        )
        return
    api = get_api_client()
    try:
        with loading_state("Loading simulated ambulances and case routes..."):
            ambulance_payload = api.list_ambulances()
            case_detail = api.get_case(case_id)
    except APIError as error:
        if error.status_code == 404:
            render_empty_state(
                "Selected case not found",
                f"Case '{case_id}' was not found in the backend. Create a new "
                "case on Emergency Input and Audio Processing.",
            )
            clear_current_case(st.session_state)
            st.query_params.clear()
        else:
            render_api_error(error)
        return
    sync_case_detail(case_detail)
    raw_ambulances = ambulance_payload.get("ambulances")
    ambulances = (
        [item for item in raw_ambulances if isinstance(item, dict)]
        if isinstance(raw_ambulances, list)
        else []
    )
    overview = build_routing_overview(case_detail, ambulances)

    st.subheader("Selected ambulance")
    selected_id = overview["selected_ambulance_id"]
    selected_ambulance = overview["selected_ambulance"]
    if selected_id is None:
        render_empty_state(
            "No ambulance selected",
            "The stored recommendation did not select a simulated ambulance for "
            "this case.",
        )
    elif isinstance(selected_ambulance, dict):
        columns = st.columns(3)
        with columns[0]:
            render_key_value("Ambulance ID", selected_ambulance.get("ambulance_id"))
            render_key_value("Call sign", selected_ambulance.get("call_sign"))
            render_key_value(
                "Status",
                format_ambulance_status(selected_ambulance.get("status")),
            )
        with columns[1]:
            render_key_value("Node", selected_ambulance.get("node_id"))
            render_key_value(
                "Vehicle type",
                selected_ambulance.get("vehicle_type"),
            )
            render_key_value("Crew count", selected_ambulance.get("crew_count"))
        with columns[2]:
            render_key_value("Speed (km/h)", selected_ambulance.get("speed_kmph"))
            render_key_value("Fuel (%)", selected_ambulance.get("fuel_pct"))
            render_key_value("Equipment", selected_ambulance.get("equipment"))
    else:
        render_key_value("Selected ambulance ID", selected_id)
        st.warning(
            "The selected ambulance ID was not present in the GET /api/ambulances "
            "response. No substitute ambulance is chosen by the UI."
        )

    st.subheader("Simulated route and ETA")
    if not overview["has_routes"]:
        render_empty_state(
            "No routing results yet",
            "No stored A*/Dijkstra routes were returned for this case. The "
            "routing results depend on the backend orchestrator and dataset.",
        )
    elif overview["route_not_found"]:
        st.warning(
            "The backend reported no route found for the selected ambulance. "
            "No ETA is estimated."
        )
        render_route_map([], title="Simulated route sequence (no path found)")
    else:
        render_metric_row(
            [
                (
                    "Estimated route cost (A*)",
                    format_minutes(overview["cost_min"]),
                    "Simulated travel time from the stored A* route; not a real "
                    "dispatch ETA.",
                ),
                (
                    "Distance",
                    _format_km(overview["distance_km"]),
                    "Synthetic distance from the stored route result.",
                ),
                (
                    "Explored nodes (A*)",
                    display_unknown(overview["explored_nodes"]),
                    "Explored node count reported by the stored A* result.",
                ),
                (
                    "Runtime (A*)",
                    format_duration_ms(overview["runtime_ms"]),
                    "Backend-computed route runtime; hardware dependent.",
                ),
            ]
        )
        render_route_map(
            overview["path_node_ids"],
            title="Simulated route sequence (A*)",
            cost_min=overview["cost_min"],
        )

    st.subheader("A* vs Dijkstra comparison")
    render_data_table(
        overview["comparison_rows"],
        columns={
            "algorithm": "Algorithm",
            "found": "Found",
            "cost_min": "Cost (simulated minutes)",
            "distance_km": "Distance (km)",
            "explored_nodes": "Explored nodes",
            "runtime_ms": "Runtime (ms)",
            "path": "Path node IDs",
        },
        empty_message="No stored route comparison is available for this case.",
    )
    st.caption(
        "Comparison values are taken from stored route results; the dashboard "
        "does not recompute routes locally."
    )

    st.subheader("Simulated ambulances")
    st.caption(
        "All simulated units are shown, including unavailable ones. Selection is "
        "read from the stored backend recommendation; the UI never selects or "
        "computes eligibility itself."
    )
    render_data_table(
        overview["ambulance_rows"],
        columns={
            "selected": "Selection",
            "ambulance_id": "Ambulance ID",
            "call_sign": "Call sign",
            "status": "Status",
            "node_id": "Node",
            "vehicle_type": "Vehicle",
            "crew_count": "Crew",
            "speed_kmph": "Speed (km/h)",
            "fuel_pct": "Fuel (%)",
            "equipment": "Equipment",
        },
        empty_message="No simulated ambulances were returned by the API.",
    )


main()
