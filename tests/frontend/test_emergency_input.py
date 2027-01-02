"""Tests for emergency input helpers and the Emergency Input page."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.utils.clients import APIError
from app.utils.input_views import (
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
from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

PAGE_PATH = (
    Path(__file__).resolve().parents[2] / "app" / "pages" / "2_Emergency_Input.py"
)


def test_text_submission_validation() -> None:
    assert text_submission_error("") == "Enter emergency text before submitting."
    assert text_submission_error("   ") == "Enter emergency text before submitting."
    assert text_submission_error(None) == "Enter emergency text before submitting."
    assert text_submission_error("valid text") is None
    assert text_submission_error("x" * 2001) is not None
    assert text_submission_error("x" * 2000) is None


def test_audio_upload_validation_matches_documented_limits() -> None:
    assert audio_upload_error(None, None, max_upload_mb=2) is not None
    assert audio_upload_error(b"", "clip.wav", max_upload_mb=2) is not None
    assert audio_upload_error(b"data", "", max_upload_mb=2) is not None
    assert audio_upload_error(b"data", "clip.txt", max_upload_mb=2) is not None
    assert audio_upload_error(b"data", "clip.wav", max_upload_mb=2) is None
    assert (
        audio_upload_error(
            b"x" * (2 * 1024 * 1024 + 1),
            "clip.wav",
            max_upload_mb=2,
        )
        is not None
    )
    assert (
        audio_upload_error(
            b"x" * (2 * 1024 * 1024),
            "clip.wav",
            max_upload_mb=2,
        )
        is None
    )
    hint = audio_upload_hint(25)
    assert "WAV, MP3, M4A, OGG" in hint
    assert "25 MB" in hint


def test_transcript_helpers_handle_terminal_and_edit_states() -> None:
    detail = {
        "case": {
            "status": "pending_review",
            "transcript": "ASR text",
            "transcript_edited": None,
        }
    }
    assert transcript_form_default(detail) == "ASR text"
    assert transcript_form_default(None) == ""
    assert is_terminal_detail(detail) is False
    assert is_terminal_detail({"case": {"status": "approved"}}) is True
    assert transcript_update_error(None, "text") is not None
    assert transcript_update_error(detail, "") is not None
    assert transcript_update_error(detail, "x" * 5001) is not None
    assert transcript_update_error(detail, "Corrected") is None
    terminal_detail = {"case": {"status": "approved", "transcript": "ASR"}}
    assert "read-only" in (transcript_update_error(terminal_detail, "New") or "")
    assert has_transcript_changes(detail, "ASR text") is False
    assert has_transcript_changes(detail, " ASR text ") is False
    assert has_transcript_changes(detail, "Corrected") is True
    note = transcript_update_note(detail, "Corrected")
    assert "8 -> 9 characters" in note
    assert "audit event" in note


def test_describe_submission_result_is_safe() -> None:
    assert describe_submission_result(None) == "No response details available."
    assert "case identifier" in describe_submission_result({})
    text = describe_submission_result({"case_id": "case-1", "status": "pending_review"})
    assert "case-1" in text
    assert "pending_review" in text


def test_emergency_input_page_disables_empty_submissions() -> None:
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = FakeTriageAPI()
    app.run()
    assert not app.exception
    assert app.title[0].value == "Emergency Input & Audio Processing"
    assert app.button[0].proto.disabled is True
    assert app.button[1].proto.disabled is True


def test_emergency_input_page_submits_text_and_selects_case() -> None:
    fake = FakeTriageAPI()
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    app.text_area[0].input("Synthetic emergency text").run()
    assert app.button[0].proto.disabled is False
    app.button[0].click().run()
    assert not app.exception
    assert any(call[0] == "post_text" for call in fake.calls)
    assert app.session_state["current_case_id"] == "case-1"
    assert any("submitted" in item.value.lower() for item in app.success)
    transcript_area = next(
        area for area in app.text_area if area.label == "Editable transcript"
    )
    assert transcript_area is not None


def test_emergency_input_page_uploads_audio_and_shows_transcript() -> None:
    fake = FakeTriageAPI()
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    app.file_uploader[0].set_value(("clip.wav", b"RIFFfake", "audio/wav")).run()
    assert app.button[1].proto.disabled is False
    app.button[1].click().run()
    assert not app.exception
    audio_calls = [call for call in fake.calls if call[0] == "post_audio"]
    assert audio_calls == [("post_audio", "clip.wav", "8", "bn", "operator")]
    assert app.session_state["current_case_id"] == "case-1"
    assert any("Synthetic transcript." in markdown.value for markdown in app.markdown)


def test_emergency_input_page_saves_transcript_edit() -> None:
    fake = FakeTriageAPI()
    first = fake.post_text("Synthetic emergency text")
    case_id = str(first["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    transcript_area = next(
        area for area in app.text_area if area.label == "Editable transcript"
    )
    transcript_area.input("Edited synthetic transcript").run()
    save_button = next(
        button
        for button in app.button
        if button.label == "Save transcript and re-run extraction"
    )
    assert save_button.proto.disabled is False
    save_button.click().run()
    assert not app.exception
    update_calls = [call for call in fake.calls if call[0] == "update_transcript"]
    assert update_calls == [
        ("update_transcript", case_id, "Edited synthetic transcript", "operator")
    ]
    assert (
        fake.cases[case_id]["case"]["transcript_edited"]
        == "Edited synthetic transcript"
    )
    assert any("Transcript correction saved" in item.value for item in app.success)


def test_emergency_input_page_terminal_case_is_read_only() -> None:
    fake = FakeTriageAPI()
    first = fake.post_text("Synthetic emergency text")
    case_id = str(first["case_id"])
    fake.approve(case_id, "reviewer-1", "Approved for UI test")
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert not any(
        button.label == "Save transcript and re-run extraction" for button in app.button
    )
    assert any("Read-only case" in item.value for item in app.info)


def test_emergency_input_page_renders_safe_error_for_failed_submission() -> None:
    class _FailingAPI(FakeTriageAPI):
        def post_text(
            self,
            text: str,
            operator_id: str | None = None,
        ) -> dict[str, Any]:
            del text, operator_id
            raise APIError(
                status_code=503,
                code="service_unavailable",
                message="Orchestrator integration is not configured",
                correlation_id="cid-503",
            )

    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = _FailingAPI()
    app.run()
    app.text_area[0].input("Synthetic emergency text").run()
    app.button[0].click().run()
    assert not app.exception
    assert any(
        "Orchestrator integration is not configured" in item.value for item in app.error
    )
    assert any("cid-503" in item.value for item in app.error)
