"""AI Evaluation Dashboard - measured artifacts only, never demo numbers."""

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
    render_page_header,
)
from app.components.tables import render_data_table  # noqa: E402
from app.utils.charts import build_metric_bar_chart, render_plotly_chart  # noqa: E402
from app.utils.clients import APIError  # noqa: E402
from app.utils.evaluation_views import build_evaluation_overview  # noqa: E402
from app.utils.page_context import initialize_page_context  # noqa: E402
from app.utils.runtime import get_api_client  # noqa: E402


def _numeric_metrics(rows: list[dict[str, object]]) -> dict[str, float]:
    values: dict[str, float] = {}
    for row in rows:
        raw = row.get("raw")
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            values[str(row.get("metric", "metric"))] = float(raw)
    return values


def main() -> None:
    initialize_page_context()
    render_page_header(
        "AI Evaluation Dashboard",
        "Measured evaluation artifacts returned by GET /api/evaluation/summary. "
        "If no run has been recorded, every metric group shows Not yet measured.",
    )
    api = get_api_client()
    try:
        with loading_state("Loading measured evaluation summary..."):
            summary = api.evaluation_summary()
    except APIError as error:
        render_api_error(error)
        return
    overview = build_evaluation_overview(summary)
    if overview["not_measured"]:
        st.info(
            "**Not yet measured.** "
            f"{overview['message']} Run the evaluation runner to produce real "
            "artifacts before metric values can be displayed."
        )
        render_data_table(
            [
                {"metric_group": title, "status": "Not yet measured"}
                for title in overview["group_titles"]
            ],
            columns={"metric_group": "Metric group", "status": "Status"},
        )
        st.caption(
            "No illustrative or demo metrics are shown in the full-system dashboard."
        )
        return

    if overview["status"]:
        st.caption(f"Evaluation summary status: {overview['status']}")
    if overview["metadata_rows"]:
        st.subheader("Run metadata")
        render_data_table(
            overview["metadata_rows"],
            columns={"field": "Field", "value": "Value"},
        )
    if not overview["has_any_metrics"]:
        st.warning(
            "The summary status is measured, but no recognised metric values were "
            "returned. Every group remains labelled Not yet measured."
        )

    for group in overview["groups"]:
        st.subheader(group["title"])
        rows = group["rows"]
        if not rows:
            st.info("Not yet measured")
            continue
        render_data_table(
            rows,
            columns={"metric": "Metric", "value": "Measured value"},
        )
        numeric = _numeric_metrics(rows)
        if numeric:
            render_plotly_chart(
                build_metric_bar_chart(
                    numeric,
                    title=group["title"],
                    y_title="Measured value",
                ),
                empty_message="No numeric values available for this chart.",
            )
            st.caption(
                "Chart values are copied directly from the measured summary "
                "payload for this group."
            )

    st.caption("Displayed values come only from the measured artifact payload.")


main()
