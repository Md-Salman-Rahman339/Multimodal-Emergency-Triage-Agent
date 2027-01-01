"""Emergency Control Center - API-backed simulation overview page."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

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
    render_flags,
    render_key_value,
    render_metric_row,
    render_missing_fields,
    render_status_badge,
)
from app.components.tables import (  # noqa: E402
    render_audit_table,
    render_data_table,
)
from app.utils.charts import (  # noqa: E402
    build_ambulance_status_chart,
    build_case_status_chart,
    render_plotly_chart,
)
from app.utils.clients import APIError  # noqa: E402
from app.utils.control_center import build_control_center_overview  # noqa: E402
from app.utils.formatting import (  # noqa: E402
    format_input_type,
    format_timestamp,
)
from app.utils.page_context import (  # noqa: E402
    initialize_page_context,
    selected_case_id,
    sync_case_detail,
)
from app.utils.runtime import get_api_client  # noqa: E402
from app.utils.session import (  # noqa: E402
    clear_current_case,
    get_recent_cases,
)


def main() -> None:
    initialize_page_context()
    render_page_header(
        "Emergency Control Center",
        "Session overview built only from FastAPI responses and session case "
        "history. Synthetic resources only; no real dispatch data.",
    )
    api = get_api_client()
    try:
        with loading_state("Loading simulated resources..."):
            ambulance_payload = api.list_ambulances()
            hospital_payload = api.list_hospitals()
    except APIError as error:
        render_api_error(error)
        return
    ambulances = ambulance_payload.get("ambulances")
    hospitals = hospital_payload.get("hospitals")
    ambulances_list: list[dict[str, Any]] = (
        [item for item in ambulances if isinstance(item, dict)]
        if isinstance(ambulances, list)
        else []
    )
    hospitals_list: list[dict[str, Any]] = (
        [item for item in hospitals if isinstance(item, dict)]
        if isinstance(hospitals, list)
        else []
    )

    case_detail: dict[str, Any] | None = None
    case_id = selected_case_id()
    if case_id:
        try:
            with loading_state("Loading selected case..."):
                case_detail = api.get_case(case_id)
            sync_case_detail(case_detail)
        except APIError as error:
            if error.status_code == 404:
                render_empty_state(
                    "Selected case not found",
                    f"Case '{case_id}' is not stored in the backend. Use Emergency "
                    "Input to create a new case.",
                )
                clear_current_case(st.session_state)
                st.query_params.clear()
            else:
                render_api_error(error)

    recent_cases = get_recent_cases(st.session_state)
    overview = build_control_center_overview(
        recent_cases=recent_cases,
        ambulances=ambulances_list,
        hospitals=hospitals_list,
        case_detail=case_detail,
    )
    flags = overview["selected_case_flags"]
    render_metric_row(
        [
            (
                "Session cases",
                overview["total_session_cases"],
                "Cases created in this browser session from API responses.",
            ),
            (
                "Pending review",
                overview["pending_review_cases"],
                "Session cases whose latest API status is pending_review.",
            ),
            (
                "Available ambulances",
                overview["available_ambulances"],
                f"From GET /api/ambulances (of {overview['ambulance_total']} "
                "simulated units).",
            ),
            (
                "Open hospitals",
                overview["open_hospitals"],
                f"From GET /api/hospitals (of {overview['hospital_total']} "
                "simulated facilities).",
            ),
            (
                "Selected case flags",
                len(flags) if case_detail is not None else None,
                "Flags returned for the selected case, or Unknown when no case "
                "is selected.",
            ),
        ]
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Session case status")
        render_plotly_chart(
            build_case_status_chart(overview["case_status_counts"]),
            empty_message=(
                "No session cases yet. Create a case on Emergency Input and "
                "Audio Processing."
            ),
        )
    with right:
        st.subheader("Simulated ambulance status")
        render_plotly_chart(
            build_ambulance_status_chart(overview["ambulance_status_counts"]),
            empty_message="No simulated ambulance records were returned by the API.",
        )

    st.subheader("Selected case")
    case_block = case_detail.get("case") if isinstance(case_detail, dict) else None
    if isinstance(case_block, dict):
        render_status_badge("Case status", case_block.get("status"))
        detail_columns = st.columns(3)
        with detail_columns[0]:
            render_key_value("Case ID", case_block.get("case_id"))
            render_key_value(
                "Input type",
                format_input_type(case_block.get("input_type")),
            )
        with detail_columns[1]:
            render_key_value("Created", format_timestamp(case_block.get("created_at")))
            render_key_value("Updated", format_timestamp(case_block.get("updated_at")))
        with detail_columns[2]:
            render_key_value(
                "Requires human review",
                case_detail.get("requires_human_review"),
            )
            render_key_value("Disclaimer", case_detail.get("disclaimer"))
        render_missing_fields(case_detail.get("missing_fields"))
        render_flags(case_detail.get("flags"))
        render_audit_table(
            case_detail.get("audit_events", []),
            empty_message="No audit events recorded for the selected case.",
        )
    else:
        render_empty_state(
            "No selected case",
            "Create a case on Emergency Input or select an existing case from "
            "Patient Information Extraction to see its status here.",
        )

    st.subheader("Recent session activity")
    st.caption(
        "Session history contains only case summaries returned by the backend "
        "during this browser session; no CSV or mock records are used."
    )
    render_data_table(
        overview["recent_case_rows"],
        columns={
            "case_id": "Case ID",
            "status": "Status",
            "input_type": "Input",
            "created_at": "Created (UTC)",
        },
        empty_message=(
            "No cases in this session yet. Use Emergency Input and Audio "
            "Processing to create one."
        ),
    )


main()
