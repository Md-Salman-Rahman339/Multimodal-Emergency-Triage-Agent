"""Ambulance Routing & Optimization — Task 7.

Deterministic filtering selects an available ambulance using an illustrative
ETA. The route is a generated curve for visualisation only; A* and Dijkstra
are NOT implemented yet and are shown as clearly-labelled placeholders.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from utils.data_loader import load_ambulances, load_emergency_cases
from utils.layout import (
    render_empty_state,
    render_metric_card,
    render_page_header,
    render_section_title,
)
from utils.maps import build_routing_map
from utils.simulation import (
    ILLUSTRATIVE_SPEED_KMH,
    prepare_ambulance_options,
    resolve_emergency_location,
    select_ambulance,
    simulate_route,
)

render_page_header(
    "Ambulance Routing & Optimization",
    "Simulated ambulance selection and route visualization.",
)

try:
    ambulances_df = load_ambulances()
    cases_df = load_emergency_cases()
except Exception as exc:  # noqa: BLE001
    st.error(f"Could not load the synthetic datasets: {exc}")
    st.stop()

if ambulances_df.empty:
    render_empty_state("No ambulance data in data/ambulances.csv.")
    st.stop()

submitted_cases = st.session_state.get("submitted_cases", [])
extraction_records = st.session_state.get("extraction_records", {})
emergency = resolve_emergency_location(
    submitted_cases, extraction_records, cases_df
)

render_section_title("Simulated Emergency Location")
st.markdown(
    f"**{emergency['location']}** — latitude {emergency['latitude']:.4f}, "
    f"longitude {emergency['longitude']:.4f}"
)
st.caption(
    f"Emergency location source: {emergency['source']}. All coordinates are simulated."
)

options_df = prepare_ambulance_options(
    ambulances_df, emergency["latitude"], emergency["longitude"]
)

# ---------------------------------------------------------------------------
# All simulated ambulances
# ---------------------------------------------------------------------------
render_section_title("All Simulated Ambulances")
all_display = options_df.copy()
all_display["availability"] = all_display["available"].map(
    {True: "Available", False: "Unavailable"}
)
all_table = all_display[
    ["ambulance_id", "ambulance_name", "location", "status", "availability"]
]
st.dataframe(all_table, hide_index=True, width="stretch")

# ---------------------------------------------------------------------------
# Deterministic filtering: keep only available ambulances
# ---------------------------------------------------------------------------
render_section_title("Available Ambulance Options (Filtered)")
available_df = options_df[options_df["available"]].copy()
selected = None

if available_df.empty:
    render_empty_state(
        "No available ambulances after filtering. All units are Busy or Out of Service."
    )
else:
    filtered_table = available_df[
        [
            "ambulance_id",
            "ambulance_name",
            "location",
            "distance_km",
            "route_cost_km",
            "eta_minutes",
        ]
    ].rename(
        columns={
            "distance_km": "Straight-line km (illustrative)",
            "route_cost_km": "Route cost km (illustrative)",
            "eta_minutes": "ETA min (illustrative)",
        }
    )
    st.dataframe(filtered_table, hide_index=True, width="stretch")
    st.caption(
        "Filtering: only ambulances whose status is 'Available' are kept. "
        "Unavailable ambulances are excluded from selection."
    )
    selected = select_ambulance(options_df)

# ---------------------------------------------------------------------------
# Selected ambulance + simulated route
# ---------------------------------------------------------------------------
render_section_title("Selected Ambulance & Simulated Route")

selected_id = None
route_coords = None
if selected is None:
    render_empty_state("No ambulance could be selected (no available units).")
else:
    selected_id = selected["ambulance_id"]
    route_coords = simulate_route(
        start=(selected["latitude"], selected["longitude"]),
        end=(emergency["latitude"], emergency["longitude"]),
    )
    metric_cols = st.columns(3)
    with metric_cols[0]:
        render_metric_card(
            "Selected Ambulance",
            selected_id,
            f"{selected['ambulance_name']} · {selected['location']}",
            "available",
        )
    with metric_cols[1]:
        render_metric_card(
            "Illustrative ETA",
            f"{selected['eta_minutes']:.1f} min",
            f"Assumes {ILLUSTRATIVE_SPEED_KMH:.0f} km/h (illustrative)",
            "neutral",
        )
    with metric_cols[2]:
        render_metric_card(
            "Route Cost",
            f"{selected['route_cost_km']:.1f} km",
            "Illustrative road-distance cost",
            "neutral",
        )
    st.caption(
        "Selection rule: keep available ambulances only, then choose the lowest "
        "illustrative ETA (tie-break: ambulance_id)."
    )

# ---------------------------------------------------------------------------
# Interactive Folium map
# ---------------------------------------------------------------------------
render_section_title("Simulated Route Map")
routing_map = build_routing_map(
    emergency=emergency,
    ambulances_df=options_df,
    selected_ambulance_id=selected_id,
    route_coords=route_coords,
)
st_folium(
    routing_map,
    height=520,
    use_container_width=True,
    returned_objects=[],
)
st.caption(
    "Simulated route: the dashed line is a generated illustrative curve, not a real "
    "road-network route. Base map tiles: OpenStreetMap."
)

# ---------------------------------------------------------------------------
# A* vs Dijkstra comparison (clearly labelled placeholders)
# ---------------------------------------------------------------------------
render_section_title("A* vs. Dijkstra (Not Implemented Yet)")
st.warning(
    "A* and Dijkstra routing algorithms are NOT implemented in this MVP. "
    "The comparison below is a clearly-labelled placeholder."
)
illustrative_cost = (
    f"{selected['route_cost_km']:.1f}" if selected is not None else "—"
)
comparison_df = pd.DataFrame(
    [
        {
            "Algorithm": "A* (planned)",
            "Illustrative route cost (km)": illustrative_cost,
            "Nodes explored": "Not computed",
            "Status": "Not implemented — future task",
        },
        {
            "Algorithm": "Dijkstra (planned)",
            "Illustrative route cost (km)": illustrative_cost,
            "Nodes explored": "Not computed",
            "Status": "Not implemented — future task",
        },
    ]
)
st.dataframe(comparison_df, hide_index=True, width="stretch")

with st.expander("What are A* and Dijkstra?"):
    st.markdown(
        "- **Dijkstra's algorithm** finds the shortest path from a start node to all "
        "other nodes by always expanding the cheapest known path. It is simple and "
        "reliable but explores many nodes.\n"
        "- **A\\*** is like Dijkstra but adds a heuristic estimate of the remaining "
        "distance to the goal, so it usually explores fewer nodes while still finding "
        "an optimal path (with an admissible heuristic).\n"
        "- Both are graph-search algorithms that need a weighted road-network graph. "
        "Implementing them on a synthetic graph is planned for a later phase."
    )

st.caption(
    "All distances, ETAs, route costs, and routes on this page are illustrative "
    "simulations for academic demonstration only."
)
