"""Emergency Input & Audio Processing — Task 5.

Capture a Bangla emergency report by text and/or audio. Audio transcription is
simulated only (Whisper is not integrated). Submitted cases are stored in
Streamlit session state, NOT written to the CSV datasets.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from utils.layout import (
    render_empty_state,
    render_page_header,
    render_section_title,
)
from utils.simulation import (
    AUDIO_SIMULATION_MESSAGE,
    EXAMPLE_EMERGENCY_TEXT,
    create_simulated_case,
    validate_emergency_text,
)
from utils.visualization import style_status_table

# Session-state containers (persist while this browser tab stays open).
st.session_state.setdefault("submitted_cases", [])
st.session_state.setdefault("last_result", None)
st.session_state.setdefault("emergency_text", "")


def _load_example_text() -> None:
    """Button callback: fill the text area with the sample Bangla report."""
    st.session_state["emergency_text"] = EXAMPLE_EMERGENCY_TEXT


render_page_header(
    "Emergency Input & Audio Processing",
    "Capture a Bangla emergency report by text or audio (processing is simulated).",
)

input_col, status_col = st.columns([3, 2], gap="large")

with input_col:
    render_section_title("Emergency Report")
    st.button(
        "Load example input",
        on_click=_load_example_text,
        help="Fill the text box with a sample Bangla emergency report.",
    )
    st.text_area(
        "Emergency description (Bangla)",
        key="emergency_text",
        height=150,
        placeholder="আপনার জরুরি অবস্থা বাংলায় লিখুন...",
    )

    render_section_title("Audio Upload (simulated)")
    audio_file = st.file_uploader(
        "Upload emergency audio (WAV or MP3, optional)",
        type=["wav", "mp3"],
    )
    if audio_file is not None:
        st.info(AUDIO_SIMULATION_MESSAGE)
        st.caption(f"File: {audio_file.name} ({audio_file.size:,} bytes)")

    process_clicked = st.button(
        "Process Emergency",
        type="primary",
        width="stretch",
    )

# Handle the click BEFORE rendering the status column, so the status panel
# reflects the result in the same run.
if process_clicked:
    text_value = st.session_state.get("emergency_text", "")
    error = validate_emergency_text(text_value)
    audio_name = audio_file.name if audio_file is not None else None

    if error:
        message = error
        if audio_file is not None:
            message += (
                " Audio transcription is simulated and not implemented, so "
                "please type the description manually."
            )
        st.session_state["last_result"] = {"kind": "error", "message": message}
    else:
        sequence = len(st.session_state["submitted_cases"]) + 1
        source = "text+audio" if audio_file is not None else "text"
        case = create_simulated_case(
            text=text_value,
            sequence=sequence,
            source=source,
            audio_filename=audio_name,
        )
        st.session_state["submitted_cases"].append(case)
        st.session_state["last_result"] = {
            "kind": "success",
            "message": (
                f"Simulated emergency case {case['case_id']} created and saved "
                "to session state."
            ),
            "case": case,
        }

with status_col:
    render_section_title("Processing Status")
    last_result = st.session_state.get("last_result")
    if last_result is None:
        render_empty_state("Waiting for an emergency to be processed.")
    elif last_result["kind"] == "error":
        st.error(last_result["message"])
    else:
        st.success(last_result["message"])
        case = last_result.get("case") or {}
        if case:
            st.markdown(
                f"**Case ID:** `{case.get('case_id', '')}`  \n"
                f"**Status:** {case.get('status', '')}  \n"
                f"**Source:** {case.get('source', '')}  \n"
                f"**Created at:** {case.get('created_at', '')}"
            )
    st.caption(
        "Audio transcription is simulated. No real speech recognition is running."
    )

render_section_title("Session History — Submitted Cases")
submitted = st.session_state.get("submitted_cases", [])
if not submitted:
    render_empty_state("No simulated cases submitted in this session yet.")
else:
    history_df = pd.DataFrame(submitted)
    display_columns = [
        "case_id",
        "created_at",
        "source",
        "status",
        "location",
        "category",
        "reported_description",
        "audio_filename",
    ]
    for column in display_columns:
        if column not in history_df.columns:
            history_df[column] = ""
    history_df = history_df[display_columns].fillna("")
    st.dataframe(
        style_status_table(history_df, "status"),
        hide_index=True,
        width="stretch",
    )
    st.caption(
        f"{len(submitted)} simulated case(s) stored in this browser session. "
        "These cases are NOT written to the CSV datasets."
    )
