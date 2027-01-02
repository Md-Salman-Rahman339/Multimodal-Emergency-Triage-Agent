"""Synthetic route visualisation for the ambulance routing page.

The backend API exposes route node IDs and costs but no graph node coordinates.
To avoid inventing geographic data, this component renders an explicitly
labelled schematic sequence of the returned node IDs instead of a fake map.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import streamlit as st

from app.utils.formatting import format_minutes

ROUTE_MAP_CAPTION = (
    "Synthetic node sequence schematic only. The API does not provide road-node "
    "coordinates, so this is not a geographic map or navigation instruction."
)


def build_route_sequence_figure(
    path_node_ids: Sequence[str],
    *,
    title: str = "Simulated route sequence",
) -> Any | None:
    """Build a Plotly figure showing route nodes in returned order."""
    if not path_node_ids:
        return None
    import plotly.graph_objects as go

    steps = list(range(1, len(path_node_ids) + 1))
    labels = [str(node_id) for node_id in path_node_ids]
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=steps,
            y=[0 for _ in steps],
            mode="lines+markers+text",
            text=labels,
            textposition="top center",
            hovertemplate="Step %{x}<br>Node: %{text}<extra></extra>",
            name="Simulated route",
        )
    )
    figure.update_layout(
        title=title,
        xaxis_title="Route step (synthetic node order)",
        showlegend=False,
        height=260,
        margin={"l": 20, "r": 20, "t": 50, "b": 20},
    )
    figure.update_yaxes(visible=False)
    return figure


def render_route_map(
    path_node_ids: Sequence[str],
    *,
    title: str = "Simulated route sequence",
    cost_min: float | None = None,
) -> None:
    """Render the synthetic route sequence with a clear non-geographic caption."""
    figure = build_route_sequence_figure(path_node_ids, title=title)
    if figure is None:
        st.info("No route path available to display.")
        return
    if cost_min is not None:
        st.caption(f"Stored route cost: {format_minutes(cost_min)} (simulated).")
    st.plotly_chart(
        figure,
        use_container_width=True,
        config={"displaylogo": False},
    )
    st.caption(ROUTE_MAP_CAPTION)


__all__ = [
    "ROUTE_MAP_CAPTION",
    "build_route_sequence_figure",
    "render_route_map",
]
