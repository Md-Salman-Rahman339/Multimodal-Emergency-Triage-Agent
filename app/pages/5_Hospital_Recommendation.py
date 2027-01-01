"""Hospital Recommendation and human review page."""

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
    render_flags,
    render_key_value,
    render_status_badge,
)
from app.components.review_controls import render_review_controls  # noqa: E402
from app.components.tables import render_data_table  # noqa: E402
from app.utils.clients import APIError  # noqa: E402
from app.utils.hospital_views import build_hospital_overview  # noqa: E402
from app.utils.page_context import (  # noqa: E402
    apply_case_result,
    current_operator_id,
    initialize_page_context,
    selected_case_id,
    sync_case_detail,
)
from app.utils.runtime import get_api_client  # noqa: E402
from app.utils.session import clear_current_case  # noqa: E402


def main() -> None:
    initialize_page_context()
    render_page_header(
        "Hospital Recommendation",
        "Backend-computed hospital eligibility, ranking, citations and explicit "
        "human approval or rejection. Eligibility is never computed in the UI.",
    )
    case_id = selected_case_id()
    if not case_id:
        render_empty_state(
            "No case selected",
            "Create a case on Emergency Input, then review the stored hospital "
            "recommendation here.",
        )
        return
    api = get_api_client()
    operator_id = current_operator_id()
    try:
        with loading_state("Loading simulated hospitals and case recommendation..."):
            hospital_payload = api.list_hospitals()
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
    raw_hospitals = hospital_payload.get("hospitals")
    hospitals = (
        [item for item in raw_hospitals if isinstance(item, dict)]
        if isinstance(raw_hospitals, list)
        else []
    )
    overview = build_hospital_overview(case_detail, hospitals)
    case_block = case_detail.get("case")
    status = case_block.get("status") if isinstance(case_block, dict) else None
    render_status_badge("Case status", status)
    render_flags(case_detail.get("flags"))

    st.subheader("Stored recommendation")
    explanation = overview["explanation"]
    if overview["has_recommendation"] and explanation:
        render_key_value("Recommendation ID", explanation.get("recommendation_id"))
        render_key_value("Recommendation status", explanation.get("status"))
        render_key_value("Summary", explanation.get("summary"))
        render_key_value(
            "Selected hospital ID",
            explanation.get("selected_hospital_id"),
        )
        render_key_value(
            "Selected ambulance ID",
            explanation.get("selected_ambulance_id"),
        )
        render_key_value("Reasons", explanation.get("reasons"))
        render_key_value("Created", explanation.get("created_at"))
        render_key_value("Updated", explanation.get("updated_at"))
        render_flags(explanation.get("flags"))
    else:
        render_empty_state(
            "No recommendation stored",
            "No recommendation summary is stored for this case yet. Run the "
            "backend pipeline or recompute the recommendation once ready.",
        )

    st.subheader("Eligible ranked hospitals")
    st.caption(
        "Eligibility, exclusions, costs and ranking come from the stored backend "
        "recommendation; this page does not compute eligibility."
    )
    render_data_table(
        overview["ranked_rows"],
        columns={
            "rank": "Rank",
            "hospital_id": "Hospital ID",
            "name": "Hospital",
            "status": "Status",
            "ed_beds_free": "Free ED beds",
            "estimated_cost_min": "Estimated route cost",
            "reason": "Explanation",
        },
        empty_message="No eligible hospitals in the stored recommendation.",
    )

    st.subheader("Excluded hospitals and reasons")
    render_data_table(
        overview["excluded_rows"],
        columns={
            "hospital_id": "Hospital ID",
            "name": "Hospital",
            "status": "Status",
            "reason": "Exclusion reason",
        },
        empty_message="No hospitals were excluded by the stored recommendation.",
    )

    st.subheader("Protocol citations")
    render_data_table(
        overview["citation_rows"],
        columns={
            "rank": "Rank",
            "chunk_id": "Chunk ID",
            "similarity": "Similarity",
            "cited_text": "Cited excerpt",
        },
        empty_message="No protocol citations are stored for this recommendation.",
    )

    st.subheader("Simulated hospital directory")
    render_data_table(
        overview["hospital_rows"],
        columns={
            "hospital_id": "Hospital ID",
            "name": "Hospital",
            "node_id": "Node",
            "status": "Status",
            "ed_active": "ED active",
            "ed_beds_free": "Free ED beds",
            "capacity": "Capacity",
            "facilities": "Facilities",
        },
        empty_message="No simulated hospitals were returned by the API.",
    )

    st.subheader("Recommendation actions")
    if status == "pending_review":
        if st.button(
            "Recompute recommendation",
            key="recompute_recommendation_button",
            help="Ask the backend to recompute the recommendation for this case.",
        ):
            try:
                with loading_state("Recomputing recommendation on the backend..."):
                    recompute_result = api.post_recommendation(case_id)
            except APIError as error:
                render_api_error(error)
            else:
                apply_case_result(recompute_result)
                st.success(
                    "Recommendation recomputed by the backend. Updated flags: "
                    "review the refreshed data on the next interaction."
                )
                render_flags(recompute_result.get("flags"))
    else:
        st.caption(
            "Recomputation is available only for cases in pending_review status."
        )

    render_review_controls(case_detail, api, operator_id=operator_id)


main()
