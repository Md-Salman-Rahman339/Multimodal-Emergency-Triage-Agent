"""Emergency Control Center — operational overview.

Implemented in Task 4. For now this page shows a placeholder.
"""

from __future__ import annotations

from utils.layout import render_page_header, render_placeholder

render_page_header(
    "Emergency Control Center",
    "Live operational overview of the simulated emergency-response workflow.",
)

render_placeholder(
    "Dashboard coming in Task 4",
    "This page will display total emergency cases, available and busy ambulances, "
    "hospital count, cases awaiting human review, recent activity, and "
    "ambulance/case charts built with Pandas and Plotly.",
)
