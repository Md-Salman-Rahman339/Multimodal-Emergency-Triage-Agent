"""Hospital Recommendation and Human Review — Task 8.

Deterministic filtering (ED status, capacity, required simulated facilities)
and ranking by illustrative travel time, followed by a simulated human operator
Approve / Reject decision stored in Streamlit session state.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from utils.data_loader import load_emergency_cases, load_hospitals
from utils.layout import (
    render_empty_state,
    render_metric_card,
    render_page_header,
    render_section_title,
    render_status_badges,
)
from utils.simulation import (
    DEFAULT_REQUIRED_FACILITIES,
    ILLUSTRATIVE_SPEED_KMH,
    all_facility_options,
    prepare_hospital_options,
    rank_eligible_hospitals,
    resolve_emergency_location,
)

render_page_header(
    "Hospital Recommendation",
    "Deterministic hospital filtering, ranking, and human operator review.",
)

try:
    hospitals_df = load_hospitals()
    cases_df = load_emergency_cases()
except Exception as exc:  # noqa: BLE001
    st.error(f"Could not load the synthetic datasets: {exc}")
    st.stop()

if hospitals_df.empty:
    render_empty_state("No hospital data in data/hospitals.csv.")
    st.stop()

submitted_cases = st.session_state.get("submitted_cases", [])
extraction_records = st.session_state.get("extraction_records", {})
emergency = resolve_emergency_location(
    submitted_cases, extraction_records, cases_df
)
scenario_key = (
    submitted_cases[-1]["case_id"]
    if submitted_cases
    else f"csv-{emergency['location']}"
)

render_section_title("Simulated Emergency Location")
st.markdown(
    f"**{emergency['location']}** — latitude {emergency['latitude']:.4f}, "
    f"longitude {emergency['longitude']:.4f}"
)
st.caption(
    f"Emergency location source: {emergency['source']}. "
    f"Scenario key: {scenario_key}. All data is simulated."
)

# ---------------------------------------------------------------------------
# Required simulated facilities (operator-editable deterministic rule)
# ---------------------------------------------------------------------------
facility_options = all_facility_options(hospitals_df)
default_required = [
    facility
    for facility in DEFAULT_REQUIRED_FACILITIES
    if facility in facility_options
] or facility_options[:1]

required_facilities = st.multiselect(
    "Required simulated facilities",
    options=facility_options,
    default=default_required,
    key="hospital_required_facilities",
    help=(
        "A hospital must contain every selected facility to be eligible "
        "(simulated rule, not clinical guidance)."
    ),
)
st.caption("Simulated facility requirement — not clinical guidance.")

prepared = prepare_hospital_options(
    hospitals_df,
    emergency["latitude"],
    emergency["longitude"],
    required_facilities,
)


def _style_eligibility(value: str) -> str:
    color = "#4ade80" if value == "Eligible" else "#f87171"
    return f"background-color: {color}22; color: {color}; font-weight: 600;"


# ---------------------------------------------------------------------------
# Evaluation table
# ---------------------------------------------------------------------------
render_section_title("Hospital Evaluation")
evaluation = prepared[
    [
        "hospital_id",
        "hospital_name",
        "location",
        "emergency_department_status",
        "available_capacity",
        "facilities",
        "eta_minutes",
        "eligibility",
    ]
].rename(
    columns={
        "hospital_id": "ID",
        "hospital_name": "Hospital",
        "location": "Location",
        "emergency_department_status": "ED status",
        "available_capacity": "Capacity",
        "facilities": "Simulated facilities",
        "eta_minutes": "Travel time (min, illustrative)",
        "eligibility": "Eligibility",
    }
)
st.dataframe(
    evaluation.style.map(_style_eligibility, subset=["Eligibility"]),
    hide_index=True,
    width="stretch",
)

render_section_title("Eligibility Explanations")
explanation_table = prepared[
    ["hospital_name", "eligibility", "explanation"]
].rename(
    columns={
        "hospital_name": "Hospital",
        "eligibility": "Eligibility",
        "explanation": "Explanation",
    }
)
st.dataframe(
    explanation_table.style.map(_style_eligibility, subset=["Eligibility"]),
    hide_index=True,
    width="stretch",
)

ranked = rank_eligible_hospitals(prepared)
eligible_count = len(ranked)
total_count = len(prepared)

# ---------------------------------------------------------------------------
# Recommendation
# ---------------------------------------------------------------------------
render_section_title("Recommended Hospital")
if ranked.empty:
    render_empty_state(
        "No hospital meets the simulated requirements "
        "(ED Open, capacity > 0, required facilities present)."
    )
    st.stop()

recommended = ranked.iloc[0].to_dict()
alternatives = ranked.iloc[1:]

metric_cols = st.columns(3)
with metric_cols[0]:
    render_metric_card(
        "Recommended Hospital",
        recommended["hospital_id"],
        f"{recommended['hospital_name']} · {recommended['location']}",
        "available",
    )
with metric_cols[1]:
    render_metric_card(
        "Illustrative Travel Time",
        f"{recommended['eta_minutes']:.1f} min",
        f"Assumes {ILLUSTRATIVE_SPEED_KMH:.0f} km/h (illustrative)",
        "neutral",
    )
with metric_cols[2]:
    render_metric_card(
        "Eligible / Total",
        f"{eligible_count} / {total_count}",
        "After deterministic filtering",
        "neutral",
    )

st.success(
    f"**Recommended (simulated): {recommended['hospital_name']}** "
    f"({recommended['hospital_id']}) in {recommended['location']}. "
    f"It is eligible (ED {recommended['emergency_department_status']}, "
    f"capacity {int(recommended['available_capacity'])}, required facilities "
    f"present) and has the shortest illustrative travel time among eligible "
    f"hospitals ({recommended['eta_minutes']:.1f} min)."
)
st.markdown(
    f"- **Hospital name:** {recommended['hospital_name']}  \n"
    f"- **Location:** {recommended['location']}  \n"
    f"- **Emergency department status:** "
    f"{recommended['emergency_department_status']}  \n"
    f"- **Available capacity:** {int(recommended['available_capacity'])}  \n"
    f"- **Simulated facilities:** {recommended['facilities']}  \n"
    f"- **Estimated travel time (illustrative):** "
    f"{recommended['eta_minutes']:.1f} min  \n"
    f"- **Eligibility:** {recommended['eligibility']} — "
    f"{recommended['explanation']}"
)

# ---------------------------------------------------------------------------
# Alternative eligible hospitals
# ---------------------------------------------------------------------------
render_section_title("Alternative Eligible Hospitals")
if alternatives.empty:
    render_empty_state("No alternative eligible hospitals for the current requirements.")
else:
    alt_table = alternatives[
        [
            "hospital_id",
            "hospital_name",
            "location",
            "emergency_department_status",
            "available_capacity",
            "facilities",
            "eta_minutes",
            "explanation",
        ]
    ].copy()
    alt_table.insert(0, "Rank", range(2, len(alt_table) + 2))
    alt_table = alt_table.rename(
        columns={
            "hospital_id": "ID",
            "hospital_name": "Hospital",
            "location": "Location",
            "emergency_department_status": "ED status",
            "available_capacity": "Capacity",
            "facilities": "Simulated facilities",
            "eta_minutes": "Travel time (min, illustrative)",
            "explanation": "Eligibility explanation",
        }
    )
    st.dataframe(alt_table, hide_index=True, width="stretch")

# ---------------------------------------------------------------------------
# Operator review (Approve / Reject, stored in session state)
# ---------------------------------------------------------------------------
render_section_title("Operator Review")
decisions = st.session_state.setdefault("hospital_review_decisions", {})
stored = decisions.get(scenario_key)
if stored and stored.get("hospital_id") != recommended["hospital_id"]:
    decisions.pop(scenario_key, None)
    stored = None

notice = st.session_state.pop("hospital_review_notice", None)
if notice:
    st.success(notice)

if stored is None:
    render_status_badges(["Pending Review"])
    st.caption("No decision has been recorded for this recommendation yet.")
else:
    render_status_badges([stored["decision"]])
    st.caption(
        f"{stored['decision']} for {stored['hospital_name']} "
        f"({stored['hospital_id']}) at {stored['decided_at']}. "
        "Stored in session state."
    )

approve_col, reject_col = st.columns(2)
with approve_col:
    approve_clicked = st.button(
        "Approve recommendation", type="primary", width="stretch"
    )
with reject_col:
    reject_clicked = st.button("Reject recommendation", width="stretch")

if approve_clicked or reject_clicked:
    decision = "Approved" if approve_clicked else "Rejected"
    decisions[scenario_key] = {
        "hospital_id": recommended["hospital_id"],
        "hospital_name": recommended["hospital_name"],
        "decision": decision,
        "decided_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "required_facilities": list(required_facilities),
    }
    st.session_state["hospital_review_notice"] = (
        f"Recommendation {decision.lower()} for {recommended['hospital_name']} "
        "(simulated decision stored in session state)."
    )
    st.rerun()

st.caption(
    "No real hospital is contacted and no real ambulance is dispatched. "
    "Human decisions are simulated and stored only in this browser session."
)
