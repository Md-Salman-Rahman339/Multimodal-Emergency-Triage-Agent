"""Emergency Control Center — operational overview dashboard.

Reads the synthetic CSV datasets, computes headline metrics with pandas, and
renders metric cards, Plotly charts, and an interactive recent-activity table.
"""

from __future__ import annotations

import streamlit as st

from utils.dashboard import compute_dashboard_metrics, get_recent_cases
from utils.data_loader import load_ambulances, load_emergency_cases, load_hospitals
from utils.layout import (
    render_empty_state,
    render_metric_card,
    render_page_header,
    render_section_title,
    render_status_badges,
)
from utils.visualization import (
    CASE_STATUS_ORDER,
    build_ambulance_status_chart,
    build_case_status_chart,
    style_status_table,
)

render_page_header(
    "Emergency Control Center",
    "Live operational overview of the simulated emergency-response workflow.",
)

# ---------------------------------------------------------------------------
# Load data (fresh on every rerun, so editing the CSVs updates the dashboard)
# ---------------------------------------------------------------------------
try:
    cases_df = load_emergency_cases()
    ambulances_df = load_ambulances()
    hospitals_df = load_hospitals()
except Exception as exc:  # noqa: BLE001 - show a friendly message on any load error
    st.error(f"Could not load the synthetic datasets: {exc}")
    st.stop()

metrics = compute_dashboard_metrics(cases_df, ambulances_df, hospitals_df)

# ---------------------------------------------------------------------------
# Metric cards
# ---------------------------------------------------------------------------
card_cols = st.columns(5)
with card_cols[0]:
    render_metric_card(
        "Total Emergency Cases",
        metrics["total_cases"],
        "All simulated cases",
        "neutral",
    )
with card_cols[1]:
    render_metric_card(
        "Available Ambulances",
        metrics["available_ambulances"],
        "Ready for dispatch",
        "available",
    )
with card_cols[2]:
    render_metric_card(
        "Busy Ambulances",
        metrics["busy_ambulances"],
        "Currently deployed",
        "warning",
    )
with card_cols[3]:
    render_metric_card(
        "Total Hospitals",
        metrics["total_hospitals"],
        "Simulated facilities",
        "neutral",
    )
with card_cols[4]:
    render_metric_card(
        "Awaiting Human Review",
        metrics["awaiting_review"],
        "Needs operator review",
        "pending",
    )

# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
left, right = st.columns(2, gap="large")
with left:
    render_section_title("Ambulance Availability")
    if ambulances_df.empty:
        render_empty_state("No ambulance data in data/ambulances.csv.")
    else:
        st.plotly_chart(
            build_ambulance_status_chart(ambulances_df), theme=None, width="stretch"
        )

with right:
    render_section_title("Emergency Case Status")
    if cases_df.empty:
        render_empty_state("No emergency case data in data/emergency_cases.csv.")
    else:
        st.plotly_chart(
            build_case_status_chart(cases_df), theme=None, width="stretch"
        )

# ---------------------------------------------------------------------------
# Recent emergency activity
# ---------------------------------------------------------------------------
present_statuses = [
    status
    for status in CASE_STATUS_ORDER
    if (cases_df["status"].astype(str).str.strip() == status).any()
]
if present_statuses:
    st.caption("Case status key")
    render_status_badges(present_statuses)

title_col, action_col = st.columns([5, 1], vertical_alignment="bottom")
with title_col:
    render_section_title("Recent Emergency Activity")
with action_col:
    if st.button("Refresh data", width="stretch"):
        st.rerun()

only_review = st.checkbox(
    "Show only cases awaiting human review",
    value=False,
)

recent_df = get_recent_cases(
    cases_df,
    limit=8,
    status_filter="Awaiting Human Review" if only_review else None,
)

if recent_df.empty:
    render_empty_state("No emergency cases match the current view.")
else:
    st.dataframe(
        style_status_table(recent_df, "status"),
        hide_index=True,
        width="stretch",
    )

st.caption(
    "Source: synthetic datasets in data/ (emergency_cases.csv, ambulances.csv, "
    "hospitals.csv). The dashboard reloads the CSV files on every rerun, so "
    "changes appear after refreshing or clicking 'Refresh data'."
)
