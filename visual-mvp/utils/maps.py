"""Folium map builder for the simulated ambulance routing page.

Everything drawn here is illustrative: markers for the simulated emergency
location and ambulance positions, and a generated curve for the "route".
"""

from __future__ import annotations

import folium
import pandas as pd

_STATUS_COLORS = {
    "available": "#22c55e",
    "busy": "#f59e0b",
    "out of service": "#ef4444",
}
_DEFAULT_COLOR = "#94a3b8"


def build_routing_map(
    emergency: dict,
    ambulances_df: pd.DataFrame,
    selected_ambulance_id: str | None = None,
    route_coords: list[tuple[float, float]] | None = None,
) -> folium.Map:
    """Build an interactive Folium map of the simulated routing scenario."""
    emergency_lat = float(emergency["latitude"])
    emergency_lon = float(emergency["longitude"])

    fmap = folium.Map(
        location=[emergency_lat, emergency_lon],
        zoom_start=13,
        tiles="OpenStreetMap",
        control_scale=True,
    )

    # Simulated emergency location marker (red).
    folium.Marker(
        location=[emergency_lat, emergency_lon],
        tooltip="Simulated emergency location",
        popup=folium.Popup(
            f"<b>Simulated emergency location</b><br>{emergency.get('location', '')}",
            max_width=240,
        ),
        icon=folium.Icon(color="red", icon="info-sign"),
    ).add_to(fmap)

    # Ambulance markers (one CircleMarker per simulated ambulance).
    for _, row in ambulances_df.iterrows():
        status = str(row.get("status", "")).strip()
        color = _STATUS_COLORS.get(status.lower(), _DEFAULT_COLOR)
        ambulance_id = str(row.get("ambulance_id", ""))
        is_selected = (
            selected_ambulance_id is not None
            and ambulance_id == str(selected_ambulance_id)
        )

        popup_html = (
            f"<b>{ambulance_id}</b> — {row.get('ambulance_name', '')}<br>"
            f"Status: {status}<br>"
            f"Location: {row.get('location', '')}"
        )
        eta = row.get("eta_minutes")
        if eta is not None and pd.notna(eta):
            popup_html += f"<br>Illustrative ETA: {eta} min"
        if is_selected:
            popup_html += "<br><b>Selected ambulance (illustrative)</b>"

        folium.CircleMarker(
            location=[float(row["latitude"]), float(row["longitude"])],
            radius=9 if is_selected else 6,
            color="#f8fafc" if is_selected else color,
            weight=3 if is_selected else 2,
            fill=True,
            fill_color=color,
            fill_opacity=0.9,
            tooltip=f"{ambulance_id} ({status})",
            popup=folium.Popup(popup_html, max_width=240),
        ).add_to(fmap)

    # Simulated route drawn as a dashed curve.
    if route_coords:
        folium.PolyLine(
            locations=route_coords,
            color="#38bdf8",
            weight=5,
            opacity=0.9,
            dash_array="8 6",
            tooltip="Simulated route (illustrative, not a real road)",
        ).add_to(fmap)

    return fmap
