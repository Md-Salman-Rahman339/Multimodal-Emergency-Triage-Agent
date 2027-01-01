"""Shared presentation constants, vocabularies and UI labels.

Values mirror the backend wire contracts in ``src/triage/core/enums.py`` and the
synthetic dataset vocabulary. Keeping them in the frontend avoids importing
storage/model modules while still rendering explicit, human-readable labels.
"""

from __future__ import annotations

from typing import Final

SAFETY_BANNER_TEXT: Final[str] = (
    "Academic simulation only. Synthetic data. Not for real emergencies. "
    "Human review required."
)

EXAMPLE_EMERGENCY_TEXT: Final[str] = (
    "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।"
)

ALLOWED_AUDIO_EXTENSIONS: Final[tuple[str, ...]] = ("wav", "mp3", "m4a", "ogg")
AUDIO_CONTENT_TYPE_BY_EXTENSION: Final[dict[str, str]] = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
}

CONSCIOUSNESS_VALUES: Final[tuple[str, ...]] = (
    "unknown",
    "conscious",
    "unconscious",
)
BREATHING_VALUES: Final[tuple[str, ...]] = (
    "unknown",
    "normal",
    "difficult",
    "absent",
)
REPORTED_SYMPTOM_VOCABULARY: Final[tuple[str, ...]] = (
    "abdominal_pain",
    "bleeding",
    "breathing_difficulty",
    "burn",
    "chest_pain",
    "dizziness",
    "fever",
    "fracture",
    "headache",
    "seizure",
    "vomiting",
    "weakness",
)

CASE_STATUS_ORDER: Final[tuple[str, ...]] = (
    "received",
    "processing",
    "pending_review",
    "approved",
    "rejected",
    "failed",
)
TERMINAL_CASE_STATUSES: Final[frozenset[str]] = frozenset(
    {"approved", "rejected", "failed"}
)
AMBULANCE_STATUS_ORDER: Final[tuple[str, ...]] = (
    "available",
    "busy",
    "offline",
    "maintenance",
)
HOSPITAL_STATUS_ORDER: Final[tuple[str, ...]] = ("open", "diversion", "closed")
ALGORITHM_ORDER: Final[tuple[str, ...]] = ("astar", "dijkstra")

CASE_STATUS_LABELS: Final[dict[str, str]] = {
    "received": "Received",
    "processing": "Processing",
    "pending_review": "Pending review",
    "approved": "Approved",
    "rejected": "Rejected",
    "failed": "Failed",
}
AMBULANCE_STATUS_LABELS: Final[dict[str, str]] = {
    "available": "Available",
    "busy": "Busy",
    "offline": "Offline",
    "maintenance": "Maintenance",
}
HOSPITAL_STATUS_LABELS: Final[dict[str, str]] = {
    "open": "Open",
    "diversion": "Diversion",
    "closed": "Closed",
}
INPUT_TYPE_LABELS: Final[dict[str, str]] = {
    "text": "Text",
    "audio": "Audio",
}
CONSCIOUSNESS_LABELS: Final[dict[str, str]] = {
    "unknown": "Unknown",
    "conscious": "Conscious",
    "unconscious": "Unconscious",
}
BREATHING_LABELS: Final[dict[str, str]] = {
    "unknown": "Unknown",
    "normal": "Normal",
    "difficult": "Difficult",
    "absent": "Absent",
}
ALGORITHM_LABELS: Final[dict[str, str]] = {
    "astar": "A*",
    "dijkstra": "Dijkstra",
}
MISSING_FIELD_LABELS: Final[dict[str, str]] = {
    "location": "Location",
    "reported_symptoms": "Reported symptoms",
    "age_years": "Age",
    "consciousness": "Consciousness",
    "breathing": "Breathing",
}


def status_label(value: str | None, labels: dict[str, str] | None = None) -> str:
    """Return a readable label for a status value without guessing unknowns."""
    if value is None or not str(value).strip():
        return "Unknown"
    normalized = str(value).strip().lower()
    if labels is not None:
        return labels.get(normalized, normalized.replace("_", " ").title())
    return normalized.replace("_", " ").capitalize()
