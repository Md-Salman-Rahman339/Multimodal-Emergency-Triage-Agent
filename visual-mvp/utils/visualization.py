"""Plotly chart builders and table styling for the visual MVP.

All charts use a transparent dark layout so they blend into the Streamlit
theme defined in .streamlit/config.toml.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from pandas.io.formats.style import Styler

DEFAULT_STATUS_COLOR = "#94a3b8"

# Shared palette so charts, table cells, and badges agree on status colours.
STATUS_COLORS: dict[str, str] = {
    "Available": "#22c55e",
    "Busy": "#f59e0b",
    "Out of Service": "#ef4444",
    "Awaiting Human Review": "#facc15",
    "Awaiting Ambulance": "#fb923c",
    "Dispatched": "#38bdf8",
    "In Transit": "#3b82f6",
    "Resolved": "#22c55e",
}

AMBULANCE_STATUS_ORDER = ["Available", "Busy", "Out of Service"]
CASE_STATUS_ORDER = [
    "Awaiting Human Review",
    "Awaiting Ambulance",
    "Dispatched",
    "In Transit",
    "Resolved",
]


def _apply_dark_layout(fig: go.Figure, title: str, height: int = 300) -> None:
    """Apply the shared transparent/dark styling to a Plotly figure."""
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=14, color="#e2e8f0"),
            x=0.0,
            xanchor="left",
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#cbd5e1", size=12),
        margin=dict(l=10, r=16, t=48, b=10),
        height=height,
        showlegend=False,
        bargap=0.35,
    )


def _empty_chart(title: str, message: str) -> go.Figure:
    """Build a blank figure with a centred message for empty data."""
    fig = go.Figure()
    _apply_dark_layout(fig, title)
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=13, color="#94a3b8"),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def build_ambulance_status_chart(ambulances_df: pd.DataFrame) -> go.Figure:
    """Vertical bar chart of ambulance counts grouped by status."""
    title = "Ambulance Availability"
    if ambulances_df.empty:
        return _empty_chart(title, "No ambulance data available.")

    counts = ambulances_df["status"].astype(str).str.strip().value_counts()
    statuses = [s for s in AMBULANCE_STATUS_ORDER if counts.get(s, 0) > 0]
    statuses += [s for s in counts.index if s not in statuses and counts[s] > 0]
    if not statuses:
        return _empty_chart(title, "No ambulance status data available.")

    values = [int(counts.get(s, 0)) for s in statuses]
    colors = [STATUS_COLORS.get(s, DEFAULT_STATUS_COLOR) for s in statuses]

    fig = go.Figure(
        go.Bar(
            x=statuses,
            y=values,
            marker_color=colors,
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>ambulances=%{y}<extra></extra>",
        )
    )
    _apply_dark_layout(fig, title)
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        title_text="Status",
        tickfont=dict(color="#cbd5e1"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        dtick=1,
        range=[0, max(values) + 1],
        title_text="Number of ambulances",
        tickfont=dict(color="#94a3b8"),
    )
    return fig


def build_case_status_chart(cases_df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of emergency case counts grouped by status."""
    title = "Emergency Case Status"
    if cases_df.empty:
        return _empty_chart(title, "No emergency case data available.")

    counts = cases_df["status"].astype(str).str.strip().value_counts()
    if counts.empty:
        return _empty_chart(title, "No case status data available.")

    statuses = list(counts.index)
    values = [int(v) for v in counts.values]
    colors = [STATUS_COLORS.get(s, DEFAULT_STATUS_COLOR) for s in statuses]

    fig = go.Figure(
        go.Bar(
            x=values,
            y=statuses,
            orientation="h",
            marker_color=colors,
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>cases=%{x}<extra></extra>",
        )
    )
    _apply_dark_layout(fig, title)
    fig.update_xaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        dtick=1,
        range=[0, max(values) + 1],
        title_text="Number of cases",
        tickfont=dict(color="#94a3b8"),
    )
    fig.update_yaxes(
        showgrid=False,
        autorange="reversed",
        automargin=True,
        title_text="Status",
        tickfont=dict(color="#cbd5e1"),
    )
    return fig


def style_status_table(df: pd.DataFrame, status_column: str = "status") -> Styler:
    """Return a pandas Styler that tints the status column by status colour."""
    color_map = STATUS_COLORS
    default_color = DEFAULT_STATUS_COLOR

    def _style_status(value: object) -> str:
        color = color_map.get(str(value).strip(), default_color)
        return f"background-color: {color}22; color: {color}; font-weight: 600;"

    return df.style.map(_style_status, subset=[status_column])


# ---------------------------------------------------------------------------
# Evaluation dashboard demo charts (all data is illustrative, not measured)
# ---------------------------------------------------------------------------


def build_wer_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Bar chart of illustrative Word Error Rate by simulated condition."""
    fig = go.Figure(
        go.Bar(
            x=df["Condition"],
            y=df["WER (%)"],
            marker_color="#f59e0b",
            text=df["WER (%)"],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>WER=%{y}%<extra></extra>",
        )
    )
    _apply_dark_layout(fig, "Word Error Rate by condition (illustrative demo)")
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        tickangle=-15,
        title_text="Audio condition (illustrative demo)",
        tickfont=dict(color="#cbd5e1"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        range=[0, float(df["WER (%)"].max()) + 6],
        title_text="WER (%)",
        tickfont=dict(color="#94a3b8"),
    )
    return fig


def build_entity_f1_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart of illustrative precision / recall / F1."""
    fig = go.Figure()
    for metric, color in (
        ("Precision", "#38bdf8"),
        ("Recall", "#a78bfa"),
        ("F1", "#22c55e"),
    ):
        fig.add_trace(
            go.Bar(
                name=metric,
                x=df["Entity"],
                y=df[metric],
                marker_color=color,
                hovertemplate="%{x}<br>" + metric + "=%{y}<extra></extra>",
            )
        )
    _apply_dark_layout(
        fig, "Entity extraction Precision / Recall / F1 (illustrative demo)", height=320
    )
    fig.update_layout(
        barmode="group",
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.0,
            xanchor="right",
            x=1.0,
            font=dict(color="#cbd5e1", size=11),
        ),
        margin=dict(l=10, r=10, t=72, b=10),
        bargap=0.25,
    )
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        title_text="Extracted field",
        tickfont=dict(color="#cbd5e1"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        range=[0, 1.05],
        title_text="Score (0–1)",
        tickfont=dict(color="#94a3b8"),
    )
    return fig


def build_route_cost_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Bar chart of illustrative route cost by scenario."""
    values = df["Route cost (km, illustrative)"]
    fig = go.Figure(
        go.Bar(
            x=df["Scenario"],
            y=values,
            marker_color="#3b82f6",
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>cost=%{y} km<extra></extra>",
        )
    )
    _apply_dark_layout(fig, "Route cost by scenario (illustrative demo)")
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        tickangle=-15,
        title_text="Simulated scenario",
        tickfont=dict(color="#cbd5e1"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        range=[0, float(values.max()) + 2],
        title_text="Route cost (km, illustrative demo)",
        tickfont=dict(color="#94a3b8"),
    )
    return fig


def build_astar_dijkstra_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Grouped bar chart comparing illustrative nodes explored by A* and Dijkstra."""
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="A* (planned)",
            x=df["Scenario"],
            y=df["A* nodes explored"],
            marker_color="#22c55e",
            hovertemplate="%{x}<br>A* nodes=%{y}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Dijkstra (planned)",
            x=df["Scenario"],
            y=df["Dijkstra nodes explored"],
            marker_color="#f59e0b",
            hovertemplate="%{x}<br>Dijkstra nodes=%{y}<extra></extra>",
        )
    )
    _apply_dark_layout(
        fig, "Nodes explored: A* vs. Dijkstra (illustrative demo)", height=320
    )
    fig.update_layout(
        barmode="group",
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.0,
            xanchor="right",
            x=1.0,
            font=dict(color="#cbd5e1", size=11),
        ),
        margin=dict(l=10, r=10, t=72, b=10),
        bargap=0.25,
    )
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        tickangle=-15,
        title_text="Simulated scenario",
        tickfont=dict(color="#cbd5e1"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        title_text="Nodes explored (illustrative demo)",
        tickfont=dict(color="#94a3b8"),
    )
    return fig


def build_tool_call_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of illustrative tool-call accuracy."""
    values = df["Accuracy (%)"]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=df["Tool / step"],
            orientation="h",
            marker_color="#38bdf8",
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>accuracy=%{x}%<extra></extra>",
        )
    )
    _apply_dark_layout(fig, "Tool-call accuracy (illustrative demo)")
    fig.update_xaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        range=[0, 108],
        title_text="Accuracy (%)",
        tickfont=dict(color="#94a3b8"),
    )
    fig.update_yaxes(
        showgrid=False,
        autorange="reversed",
        automargin=True,
        title_text="Tool / step",
        tickfont=dict(color="#cbd5e1"),
    )
    return fig


def build_latency_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of illustrative processing latency by stage."""
    values = df["Latency (seconds, illustrative)"]
    fig = go.Figure(
        go.Bar(
            x=values,
            y=df["Stage"],
            orientation="h",
            marker_color="#a78bfa",
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>latency=%{x} s<extra></extra>",
        )
    )
    _apply_dark_layout(fig, "Processing latency by stage (illustrative demo)")
    fig.update_xaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        range=[0, float(values.max()) + 0.5],
        title_text="Seconds (illustrative demo)",
        tickfont=dict(color="#94a3b8"),
    )
    fig.update_yaxes(
        showgrid=False,
        autorange="reversed",
        automargin=True,
        title_text="Pipeline stage",
        tickfont=dict(color="#cbd5e1"),
    )
    return fig


def build_safety_failures_demo_chart(df: pd.DataFrame) -> go.Figure:
    """Bar chart of illustrative safety-failure counts by category."""
    values = df["Count (illustrative demo)"]
    fig = go.Figure(
        go.Bar(
            x=df["Failure category"],
            y=values,
            marker_color="#ef4444",
            text=values,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}<br>count=%{y}<extra></extra>",
        )
    )
    _apply_dark_layout(fig, "Safety failures tracked (illustrative demo)")
    fig.update_xaxes(
        showgrid=False,
        automargin=True,
        tickangle=-10,
        title_text="Failure category",
        tickfont=dict(color="#cbd5e1"),
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="rgba(148,163,184,0.14)",
        zeroline=False,
        automargin=True,
        dtick=1,
        range=[0, float(values.max()) + 1],
        title_text="Count (illustrative demo)",
        tickfont=dict(color="#94a3b8"),
    )
    return fig
