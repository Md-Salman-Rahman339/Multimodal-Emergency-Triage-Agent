"""Validation and display helpers for emergency input and transcript editing."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.utils.constants import (
    ALLOWED_AUDIO_EXTENSIONS,
    TERMINAL_CASE_STATUSES,
)
from app.utils.formatting import UNKNOWN_LABEL

MAX_TEXT_LENGTH = 2000
MAX_TRANSCRIPT_LENGTH = 5000


def text_submission_error(
    text: str | None, *, max_length: int = MAX_TEXT_LENGTH
) -> str | None:
    """Return a user-facing validation message for emergency text, if invalid."""
    if not isinstance(text, str) or not text.strip():
        return "Enter emergency text before submitting."
    if len(text.strip()) > max_length:
        return f"Emergency text must be {max_length:,} characters or fewer."
    return None


def audio_upload_error(
    file_bytes: bytes | None,
    filename: str | None,
    *,
    max_upload_mb: int,
) -> str | None:
    """Validate an uploaded audio file against documented UI/backend limits."""
    if not file_bytes:
        return "Upload an audio file before submitting."
    name = (filename or "").strip()
    if not name:
        return "The uploaded audio file must have a filename."
    suffix = ""
    if "." in name:
        suffix = "." + name.rsplit(".", 1)[1].lower()
    if suffix.lstrip(".") not in ALLOWED_AUDIO_EXTENSIONS:
        allowed = ", ".join(ext.upper() for ext in ALLOWED_AUDIO_EXTENSIONS)
        return f"Only {allowed} audio files are supported."
    if len(file_bytes) > max_upload_mb * 1024 * 1024:
        return f"Audio upload must be {max_upload_mb} MB or smaller."
    return None


def audio_upload_hint(max_upload_mb: int) -> str:
    """Build the uploader hint text from configured/backend limits."""
    allowed = ", ".join(ext.upper() for ext in ALLOWED_AUDIO_EXTENSIONS)
    return (
        f"Accepted formats: {allowed}. Maximum upload size: {max_upload_mb} MB. "
        "Audio is processed by the configured backend ASR pipeline; this project "
        "is an academic simulation only."
    )


def case_status_from_detail(case_detail: Mapping[str, Any] | None) -> str | None:
    """Return the case status from a case-detail payload, if present."""
    if not isinstance(case_detail, Mapping):
        return None
    case = case_detail.get("case")
    if not isinstance(case, Mapping):
        return None
    status = case.get("status")
    return status if isinstance(status, str) and status.strip() else None


def is_terminal_detail(case_detail: Mapping[str, Any] | None) -> bool:
    """Whether a case-detail payload describes a terminal read-only case."""
    return case_status_from_detail(case_detail) in TERMINAL_CASE_STATUSES


def transcript_form_default(case_detail: Mapping[str, Any] | None) -> str:
    """Choose the editable transcript default from the case detail payload."""
    if not isinstance(case_detail, Mapping):
        return ""
    case = case_detail.get("case")
    if not isinstance(case, Mapping):
        return ""
    for key in ("transcript_edited", "transcript"):
        value = case.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def transcript_update_error(
    case_detail: Mapping[str, Any] | None,
    transcript_edited: str | None,
    *,
    max_length: int = MAX_TRANSCRIPT_LENGTH,
) -> str | None:
    """Return a validation message for transcript edits, if invalid."""
    status = case_status_from_detail(case_detail)
    if status is None:
        return "No case is selected for transcript editing."
    if status in TERMINAL_CASE_STATUSES:
        return "This case is read-only and cannot be edited."
    if not isinstance(transcript_edited, str) or not transcript_edited.strip():
        return "Transcript must not be empty."
    if len(transcript_edited.strip()) > max_length:
        return f"Transcript must be {max_length:,} characters or fewer."
    return None


def has_transcript_changes(
    case_detail: Mapping[str, Any] | None,
    transcript_edited: str | None,
) -> bool:
    """Whether the transcript form differs from the stored transcript value."""
    if not isinstance(transcript_edited, str):
        return False
    current = transcript_form_default(case_detail)
    return transcript_edited.strip() != current.strip()


def transcript_update_note(
    case_detail: Mapping[str, Any] | None,
    transcript_edited: str,
) -> str:
    """Describe a transcript edit without fabricating extraction results."""
    original_length = len(transcript_form_default(case_detail))
    new_length = len(transcript_edited.strip())
    return (
        f"Transcript edited ({original_length} -> {new_length} characters). "
        "The backend re-runs transcript processing and extraction and records an "
        "audit event."
    )


def describe_submission_result(result: Mapping[str, Any] | None) -> str:
    """Summarize a submission response using only API-returned fields."""
    if not isinstance(result, Mapping):
        return "No response details available."
    case_id = result.get("case_id")
    status = result.get("status")
    if not isinstance(case_id, str) or not case_id.strip():
        return "The backend response did not include a case identifier."
    status_text = (
        status.strip() if isinstance(status, str) and status.strip() else UNKNOWN_LABEL
    )
    return f"Case {case_id.strip()} created with status {status_text}."


__all__ = [
    "MAX_TEXT_LENGTH",
    "MAX_TRANSCRIPT_LENGTH",
    "audio_upload_error",
    "audio_upload_hint",
    "case_status_from_detail",
    "describe_submission_result",
    "has_transcript_changes",
    "is_terminal_detail",
    "text_submission_error",
    "transcript_form_default",
    "transcript_update_error",
    "transcript_update_note",
]
