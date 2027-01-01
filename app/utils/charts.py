"""Plotly figure builders for API-backed dashboard charts."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import streamlit as st

from app.utils.constants import (
    AMBULANCE_STATUS_LABELS,
    AMBULANCE_STATUS_ORDER,
    CASE_STATUS_LABELS,
    CASE_STATUS_ORDER,
)

_PALETTE = [
    "#3b82f6",
    "#22c55e",
    "#f59e0b",
    "#ef4444",
    "#a855f7",
    "#06b6d4",
    "#84cc16",
]


def build_count_bar_figure(
    labels: Sequence[str],
    values: Sequence[int | float],
    *,
    title: str,
    x_title: str = "Category",
    y_title: str = "Count",
) -> Any | None:
    """Build a simple bar chart from explicit labels and API-derived counts."""
    if not labels or not values:
        return None
    import plotly.graph_objects as go

    figure = go.Figure(
        data=[
            go.Bar(
                x=list(labels),
                y=list(values),
                marker_color=_PALETTE[: len(labels) or 1],
                text=[str(value) for value in values],
                textposition="auto",
            )
        ]
    )
    figure.update_layout(
        title=title,
        xaxis_title=x_title,
        yaxis_title=y_title,
        showlegend=False,
        height=320,
        margin={"l": 30, "r": 20, "t": 50, "b": 30},
    )
    return figure


def _ordered_statuses(
    counts: Mapping[str, int],
    order: Sequence[str],
) -> list[str]:
    present = {str(key) for key in counts}
    ordered = [status for status in order if status in present]
    ordered.extend(sorted(present - set(ordered)))
    return ordered


def build_case_status_chart(status_counts: Mapping[str, int]) -> Any | None:
    """Build the session case-status distribution chart."""
    statuses = _ordered_statuses(status_counts, CASE_STATUS_ORDER)
    if not statuses:
        return None
    labels = [
        CASE_STATUS_LABELS.get(status, status.replace("_", " ").title())
        for status in statuses
    ]
    values = [int(status_counts.get(status, 0)) for status in statuses]
    return build_count_bar_figure(
        labels,
        values,
        title="Session case status distribution",
        x_title="Case status",
    )


def build_ambulance_status_chart(status_counts: Mapping[str, int]) -> Any | None:
    """Build the simulated ambulance availability chart."""
    statuses = _ordered_statuses(status_counts, AMBULANCE_STATUS_ORDER)
    if not statuses:
        return None
    labels = [
        AMBULANCE_STATUS_LABELS.get(status, status.replace("_", " ").title())
        for status in statuses
    ]
    values = [int(status_counts.get(status, 0)) for status in statuses]
    return build_count_bar_figure(
        labels,
        values,
        title="Simulated ambulance status",
        x_title="Ambulance status",
    )


def build_metric_bar_chart(
    metric_values: Mapping[str, Any],
    *,
    title: str,
    y_title: str = "Measured value",
) -> Any | None:
    """Build a bar chart only from finite measured metric values."""
    labels: list[str] = []
    values: list[float] = []
    for key, raw_value in metric_values.items():
        if isinstance(raw_value, bool) or raw_value is None:
            continue
        try:
            number = float(raw_value)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(number):
            continue
        labels.append(str(key))
        values.append(number)
    if not labels:
        return None
    return build_count_bar_figure(
        labels,
        values,
        title=title,
        x_title="Metric",
        y_title=y_title,
    )


def render_plotly_chart(
    figure: Any | None,
    *,
    empty_message: str = "No chart data available.",
) -> None:
    """Render a Plotly figure or an explicit empty message."""
    if figure is None:
        st.info(empty_message)
        return
    st.plotly_chart(
        figure,
        use_container_width=True,
        config={"displaylogo": False},
    )


__all__ = [
    "build_ambulance_status_chart",
    "build_case_status_chart",
    "build_count_bar_figure",
    "build_metric_bar_chart",
    "render_plotly_chart",
]
