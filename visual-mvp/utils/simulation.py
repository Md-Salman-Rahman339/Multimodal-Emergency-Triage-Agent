"""Deterministic simulation helpers for the visual MVP.

No real AI, no real medical logic, and no network calls live here. These
functions only create clearly-labelled simulated records for the academic
prototype.
"""

from __future__ import annotations

from datetime import datetime

EXAMPLE_EMERGENCY_TEXT = (
    "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।"
)

NEW_CASE_STATUS = "Awaiting Human Review"

AUDIO_SIMULATION_MESSAGE = (
    "Audio uploaded successfully. Transcription is currently simulated. "
    "Whisper integration is not implemented."
)


def make_case_id(sequence: int) -> str:
    """Return a deterministic simulated case id, e.g. SIM-001."""
    return f"SIM-{sequence:03d}"


def validate_emergency_text(text: str) -> str | None:
    """Return an error message if the text is not acceptable, else None."""
    cleaned = (text or "").strip()
    if not cleaned:
        return "Please enter an emergency description before processing."
    if len(cleaned) < 3:
        return "The emergency description is too short. Please add more detail."
    return None


def create_simulated_case(
    text: str,
    sequence: int,
    source: str = "text",
    audio_filename: str | None = None,
    created_at: str | None = None,
) -> dict[str, str]:
    """Create a simulated emergency case dictionary.

    Fields we do not know yet are stored as "Unknown" (never invented).
    The record lives only in Streamlit session state; it is not written to the
    CSV datasets.
    """
    timestamp = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {
        "case_id": make_case_id(sequence),
        "reported_description": (text or "").strip(),
        "location": "Unknown",
        "category": "Unknown",
        "status": NEW_CASE_STATUS,
        "created_at": timestamp,
        "assigned_ambulance": "",
        "recommended_hospital": "",
        "source": source,
        "audio_filename": audio_filename or "",
    }
