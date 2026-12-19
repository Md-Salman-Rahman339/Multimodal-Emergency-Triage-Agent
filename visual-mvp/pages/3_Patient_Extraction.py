"""Patient Information Extraction — Task 6.

Deterministic, simulated extraction of structured fields from the reported
description. No LLM and no medical diagnosis are used. Operator edits and the
human-review status are persisted in Streamlit session state.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from utils.layout import (
    render_empty_state,
    render_metric_card,
    render_missing_fields,
    render_page_header,
    render_section_title,
    render_status_badges,
)
from utils.simulation import (
    FIELD_LABELS,
    REVIEW_DONE,
    REVIEW_EDITED,
    REVIEW_PENDING,
    UNKNOWN,
    clean_field_value,
    extract_patient_info,
    get_missing_fields,
    illustrative_confidence,
)

render_page_header(
    "Patient Information Extraction",
    "Deterministic, simulated extraction of structured fields from the report.",
)

submitted_cases = st.session_state.get("submitted_cases", [])
if not submitted_cases:
    render_empty_state(
        "No submitted case found in this session. Go to 'Emergency Input & "
        "Audio Processing', submit a report, then return here."
    )
    st.stop()

# Pick which submitted case to review (newest first).
latest_first = [case["case_id"] for case in reversed(submitted_cases)]
selected_id = st.selectbox("Select submitted case", options=latest_first, index=0)
case = next(c for c in submitted_cases if c["case_id"] == selected_id)
case_id = case["case_id"]

# One extraction record per case, persisted in session state.
records = st.session_state.setdefault("extraction_records", {})
if case_id not in records:
    auto_fields = extract_patient_info(case.get("reported_description", ""))
    records[case_id] = {
        "case_id": case_id,
        "reported_description": case.get("reported_description", ""),
        "auto_fields": dict(auto_fields),
        "fields": dict(auto_fields),
        "review_status": REVIEW_PENDING,
        "saved_at": None,
    }
record = records[case_id]

# If a save just happened, sync cleaned values back into the widget keys
# before the form widgets are created (allowed only before instantiation).
pending_sync = st.session_state.pop("extraction_pending_sync", None)
if pending_sync and pending_sync.get("case_id") == case_id:
    for field_key, value in pending_sync["fields"].items():
        st.session_state[f"extract_{case_id}_{field_key}"] = value

# Initialise editable widget values from the saved record when absent.
for field_key, value in record["fields"].items():
    widget_key = f"extract_{case_id}_{field_key}"
    if widget_key not in st.session_state:
        st.session_state[widget_key] = value

render_section_title("Original Report")
st.info(record["reported_description"])

notice = st.session_state.pop("extraction_notice", None)
if notice:
    st.success(notice)

# ---------------------------------------------------------------------------
# Extraction result display
# ---------------------------------------------------------------------------
render_section_title("Extraction Result")

summary_rows = []
for field_key, label in FIELD_LABELS.items():
    value = record["fields"].get(field_key, UNKNOWN)
    missing = str(value).strip() == "" or str(value).strip().lower() == "unknown"
    summary_rows.append(
        {
            "Field": label,
            "Extracted value": value,
            "Indicator": "Unknown" if missing else "Extracted",
        }
    )
summary_df = pd.DataFrame(summary_rows)


def _style_indicator(value: str) -> str:
    color = "#facc15" if value == "Unknown" else "#4ade80"
    return f"background-color: {color}22; color: {color}; font-weight: 600;"


st.dataframe(
    summary_df.style.map(_style_indicator, subset=["Indicator"]),
    hide_index=True,
    width="stretch",
)

render_section_title("Missing Information")
render_missing_fields(get_missing_fields(record["fields"]))

confidence = illustrative_confidence(record["fields"])
conf_col, review_col = st.columns(2)
with conf_col:
    render_metric_card(
        "Illustrative Confidence",
        f"{confidence}%",
        "Illustrative only — not a validated model score",
        "neutral",
    )
with review_col:
    render_section_title("Human Review Status")
    render_status_badges([record["review_status"]])
    if record.get("saved_at"):
        st.caption(f"Last saved: {record['saved_at']}")

st.caption(
    "Extracted values are deterministic keyword matches for simulation only. "
    "They are not a medical diagnosis and must be reviewed by a human operator."
)

# ---------------------------------------------------------------------------
# Operator review and edit form
# ---------------------------------------------------------------------------
render_section_title("Operator Review & Edit")
with st.form(f"extraction_form_{case_id}", border=True):
    edit_col_1, edit_col_2 = st.columns(2)
    with edit_col_1:
        location_value = st.text_input(
            "Location", key=f"extract_{case_id}_location"
        )
        symptoms_value = st.text_input(
            "Reported symptoms", key=f"extract_{case_id}_symptoms"
        )
        age_value = st.text_input(
            "Age (or 'Unknown')", key=f"extract_{case_id}_age"
        )
    with edit_col_2:
        consciousness_value = st.selectbox(
            "Consciousness",
            options=["Unknown", "Conscious", "Unconscious"],
            key=f"extract_{case_id}_consciousness",
        )
        breathing_value = st.selectbox(
            "Breathing status",
            options=["Unknown", "Normal", "Difficulty breathing", "Not breathing"],
            key=f"extract_{case_id}_breathing",
        )

    save_clicked = st.form_submit_button("Save changes", type="primary")
    review_clicked = st.form_submit_button("Save & mark as reviewed")

if save_clicked or review_clicked:
    cleaned = {
        "location": clean_field_value(location_value),
        "symptoms": clean_field_value(symptoms_value),
        "age": clean_field_value(age_value),
        "consciousness": consciousness_value,
        "breathing": breathing_value,
    }
    record["fields"] = cleaned
    record["review_status"] = REVIEW_DONE if review_clicked else REVIEW_EDITED
    record["saved_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    st.session_state["extraction_pending_sync"] = {
        "case_id": case_id,
        "fields": cleaned,
    }
    st.session_state["extraction_notice"] = (
        "Changes saved and marked as reviewed."
        if review_clicked
        else "Changes saved to session state."
    )
    st.rerun()
