"""Emergency Input and Audio Processing page."""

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
    render_read_only_notice,
)
from app.components.cards import (  # noqa: E402
    render_flags,
    render_key_value,
    render_missing_fields,
    render_status_badge,
)
from app.config import FrontendConfigError  # noqa: E402
from app.utils.clients import APIError, TriageAPI  # noqa: E402
from app.utils.constants import (  # noqa: E402
    ALLOWED_AUDIO_EXTENSIONS,
    EXAMPLE_EMERGENCY_TEXT,
)
from app.utils.formatting import (  # noqa: E402
    format_case_status,
    format_input_type,
)
from app.utils.input_views import (  # noqa: E402
    audio_upload_error,
    audio_upload_hint,
    describe_submission_result,
    has_transcript_changes,
    is_terminal_detail,
    text_submission_error,
    transcript_form_default,
    transcript_update_error,
    transcript_update_note,
)
from app.utils.page_context import (  # noqa: E402
    apply_case_result,
    current_operator_id,
    initialize_page_context,
    selected_case_id,
    sync_case_detail,
)
from app.utils.runtime import get_api_client, get_frontend_config  # noqa: E402
from app.utils.session import clear_current_case  # noqa: E402


def _render_submission_result(result: dict[str, Any]) -> None:
    st.subheader("Processing result")
    render_status_badge("Case status", result.get("status"))
    render_key_value("Case ID", result.get("case_id"))
    render_key_value("Input type", format_input_type(result.get("input_type")))
    render_key_value("Requires human review", result.get("requires_human_review"))
    render_missing_fields(result.get("missing_fields"))
    render_flags(result.get("flags"))
    if result.get("transcript"):
        render_key_value("ASR transcript", result.get("transcript"))
    if isinstance(result.get("asr_metadata"), dict):
        st.caption("ASR metadata (model-reported)")
        st.json(result["asr_metadata"])
    st.info(
        f"{describe_submission_result(result)} Case status: "
        f"{format_case_status(result.get('status'))}. Continue to Patient "
        "Information Extraction to review fields."
    )
    render_key_value("Disclaimer", result.get("disclaimer"))


def _render_transcript_section(api: TriageAPI, operator_id: str) -> None:
    st.divider()
    st.subheader("Transcript review and correction")
    case_id = selected_case_id()
    if not case_id:
        render_empty_state(
            "No case selected",
            "Submit text or audio above, or select an existing case, to review "
            "its transcript.",
        )
        return
    try:
        with loading_state("Loading selected case transcript..."):
            case_detail = api.get_case(case_id)
    except APIError as error:
        if error.status_code == 404:
            render_empty_state(
                "Selected case not found",
                f"Case '{case_id}' was not found in the backend. Submit a new "
                "case above.",
            )
            clear_current_case(st.session_state)
            st.query_params.clear()
        else:
            render_api_error(error)
        return
    sync_case_detail(case_detail)
    case_block = case_detail.get("case")
    if not isinstance(case_block, dict):
        render_empty_state(
            "Transcript unavailable",
            "The backend case detail did not include a case record.",
        )
        return
    render_status_badge("Case status", case_block.get("status"))
    render_key_value("Raw text input", case_block.get("raw_text"))
    render_key_value("ASR transcript", case_block.get("transcript"))
    render_key_value(
        "Operator-edited transcript",
        case_block.get("transcript_edited"),
    )
    asr_metadata = case_block.get("asr_metadata")
    if isinstance(asr_metadata, dict) and asr_metadata:
        st.caption("ASR metadata (model-reported)")
        st.json(asr_metadata)
    if is_terminal_detail(case_detail):
        render_read_only_notice(format_case_status(case_block.get("status")))
        return
    current_transcript = transcript_form_default(case_detail)
    edited_transcript = st.text_area(
        "Editable transcript",
        value=current_transcript,
        height=160,
        help=(
            "Edit and save the transcript to re-run extraction on the backend. "
            "Maximum 5,000 characters."
        ),
        key="transcript_edit_input",
    )
    change_error = transcript_update_error(case_detail, edited_transcript)
    has_changes = has_transcript_changes(case_detail, edited_transcript)
    if change_error is not None and edited_transcript:
        st.caption(change_error)
    if st.button(
        "Save transcript and re-run extraction",
        disabled=change_error is not None or not has_changes,
        key="save_transcript_button",
    ):
        try:
            with loading_state("Updating transcript and re-running extraction..."):
                transcript_result = api.update_transcript(
                    case_id,
                    edited_transcript.strip(),
                    operator_id,
                )
        except APIError as error:
            render_api_error(error)
        else:
            apply_case_result(transcript_result)
            st.success("Transcript correction saved; the backend re-ran extraction.")
            st.info(transcript_update_note(case_detail, edited_transcript))
            render_key_value(
                "Updated edited transcript",
                transcript_result.get("transcript_edited"),
            )
            render_missing_fields(transcript_result.get("missing_fields"))
            render_flags(transcript_result.get("flags"))
            render_key_value(
                "Updated case status",
                format_case_status(transcript_result.get("status")),
            )


def main() -> None:
    initialize_page_context()
    render_page_header(
        "Emergency Input & Audio Processing",
        "Create an emergency case from Bangla/Banglish text or an audio upload. "
        "Requests are sent only when you press a submit button.",
    )
    api = get_api_client()
    operator_id = current_operator_id()
    try:
        config = get_frontend_config()
    except FrontendConfigError as exc:
        st.error(f"Frontend configuration error: {exc}")
        return
    st.caption(
        "Academic simulation only. Synthetic data; do not enter real patient "
        "information. Every draft requires human review."
    )

    st.subheader("Bangla/Banglish text intake")
    st.caption(f"Example synthetic input: {EXAMPLE_EMERGENCY_TEXT}")
    emergency_text = st.text_area(
        "Emergency description (Bangla or Banglish)",
        height=150,
        help=(
            "1-2,000 characters. The backend validates input and preserves "
            "unknown fields instead of guessing."
        ),
        key="emergency_text_input",
    )
    text_error = text_submission_error(emergency_text)
    if text_error is not None and emergency_text:
        st.caption(text_error)
    if st.button(
        "Submit emergency text",
        type="primary",
        disabled=text_error is not None,
        key="submit_text_button",
    ):
        try:
            with loading_state("Submitting emergency text to the backend..."):
                text_result = api.post_text(emergency_text.strip(), operator_id)
        except APIError as error:
            render_api_error(error)
        else:
            apply_case_result(text_result)
            st.success("Emergency text submitted and processed by the backend.")
            _render_submission_result(text_result)

    st.divider()
    st.subheader("Audio upload and transcription")
    st.caption(audio_upload_hint(config.max_upload_mb))
    uploaded_audio = st.file_uploader(
        "Upload emergency audio",
        type=list(ALLOWED_AUDIO_EXTENSIONS),
        help=audio_upload_hint(config.max_upload_mb),
        key="audio_upload_input",
    )
    if st.button(
        "Submit audio for transcription",
        type="primary",
        disabled=uploaded_audio is None,
        key="submit_audio_button",
    ):
        if uploaded_audio is not None:
            file_bytes = uploaded_audio.getvalue()
            upload_error = audio_upload_error(
                file_bytes,
                uploaded_audio.name,
                max_upload_mb=config.max_upload_mb,
            )
            if upload_error is not None:
                st.error(upload_error)
            else:
                try:
                    with loading_state(
                        "Uploading audio and running backend transcription..."
                    ):
                        audio_result = api.post_audio(
                            file_bytes,
                            uploaded_audio.name,
                            operator_id,
                        )
                except APIError as error:
                    render_api_error(error)
                else:
                    apply_case_result(audio_result)
                    st.success(
                        "Audio uploaded and processed by the backend ASR pipeline."
                    )
                    _render_submission_result(audio_result)

    _render_transcript_section(api, operator_id)

    st.divider()
    st.caption(
        "Research disclaimer: transcription quality depends on the synthetic "
        "audio, accent, and noise conditions. Always verify the transcript and "
        "extracted fields as a human operator."
    )


main()
