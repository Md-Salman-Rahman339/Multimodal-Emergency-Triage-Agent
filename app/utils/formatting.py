"""Unknown-aware display formatting helpers for the Streamlit dashboard.

Nothing here invents values. Missing, null, empty and unparseable values are
rendered as explicit ``Unknown`` text; evaluation-specific missing data has its
own ``Not yet measured`` label.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from typing import Any

from app.utils.constants import (
    ALGORITHM_LABELS,
    AMBULANCE_STATUS_LABELS,
    BREATHING_LABELS,
    CASE_STATUS_LABELS,
    CONSCIOUSNESS_LABELS,
    HOSPITAL_STATUS_LABELS,
    INPUT_TYPE_LABELS,
    MISSING_FIELD_LABELS,
    status_label,
)

UNKNOWN_LABEL = "Unknown"
NOT_MEASURED_LABEL = "Not yet measured"
NOT_COMPUTED_LABEL = "Not yet computed"
_DEFAULT_TRUNCATE_LIMIT = 80


def display_unknown(value: Any, *, unknown_label: str = UNKNOWN_LABEL) -> str:
    """Render ``value`` or an explicit unknown label when it is absent."""
    if value is None:
        return unknown_label
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or unknown_label
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (list, tuple, set, dict)) and not value:
        return unknown_label
    return str(value)


def format_number(value: Any, *, digits: int = 2) -> str:
    """Format a finite numeric value, otherwise return ``Unknown``."""
    if isinstance(value, bool) or value is None:
        return UNKNOWN_LABEL
    try:
        number = float(value)
    except (TypeError, ValueError):
        return UNKNOWN_LABEL
    if not math.isfinite(number):
        return UNKNOWN_LABEL
    return f"{number:.{digits}f}"


def format_minutes(value: Any, *, digits: int = 1) -> str:
    """Format a simulated travel time in minutes."""
    formatted = format_number(value, digits=digits)
    if formatted == UNKNOWN_LABEL:
        return UNKNOWN_LABEL
    return f"{formatted} min"


def format_similarity(value: Any) -> str:
    """Format a retrieval similarity score with three decimals."""
    return format_number(value, digits=3)


def format_confidence(value: Any) -> str:
    """Format model-reported confidence, clearly marked as uncalibrated."""
    formatted = format_number(value, digits=2)
    if formatted == UNKNOWN_LABEL:
        return UNKNOWN_LABEL
    return f"{formatted} (model-reported, uncalibrated)"


def format_duration_ms(value: Any) -> str:
    """Format a duration in milliseconds."""
    formatted = format_number(value, digits=2)
    if formatted == UNKNOWN_LABEL:
        return UNKNOWN_LABEL
    return f"{formatted} ms"


def format_ratio_as_percent(value: Any, *, digits: int = 1) -> str:
    """Format a 0-1 ratio as a percentage without guessing missing values."""
    if isinstance(value, bool) or value is None:
        return UNKNOWN_LABEL
    try:
        number = float(value)
    except (TypeError, ValueError):
        return UNKNOWN_LABEL
    if not math.isfinite(number) or number < 0.0 or number > 1.0:
        return UNKNOWN_LABEL
    return f"{number * 100:.{digits}f}%"


def format_timestamp(value: Any) -> str:
    """Format an ISO-8601 timestamp in explicit UTC, or return unknown text."""
    if not isinstance(value, str) or not value.strip():
        return UNKNOWN_LABEL
    raw = value.strip()
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return raw
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    else:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.strftime("%Y-%m-%d %H:%M:%S UTC")


def format_case_status(value: Any) -> str:
    return status_label(_text_or_none(value), CASE_STATUS_LABELS)


def format_ambulance_status(value: Any) -> str:
    return status_label(_text_or_none(value), AMBULANCE_STATUS_LABELS)


def format_hospital_status(value: Any) -> str:
    return status_label(_text_or_none(value), HOSPITAL_STATUS_LABELS)


def format_input_type(value: Any) -> str:
    return status_label(_text_or_none(value), INPUT_TYPE_LABELS)


def format_consciousness(value: Any) -> str:
    return status_label(_text_or_none(value), CONSCIOUSNESS_LABELS)


def format_breathing(value: Any) -> str:
    return status_label(_text_or_none(value), BREATHING_LABELS)


def format_algorithm(value: Any) -> str:
    return status_label(_text_or_none(value), ALGORITHM_LABELS)


def format_missing_fields(missing_fields: Any) -> str:
    """Render a backend-supplied missing-field list without adding guesses."""
    if not isinstance(missing_fields, list):
        return UNKNOWN_LABEL
    if not missing_fields:
        return "None"
    labels = [MISSING_FIELD_LABELS.get(str(item), str(item)) for item in missing_fields]
    return ", ".join(labels)


def format_flags(flags: Any) -> str:
    """Render backend flags as a readable comma-separated list."""
    if not isinstance(flags, list):
        return UNKNOWN_LABEL
    if not flags:
        return "None"
    return ", ".join(str(item) for item in flags)


def truncate_text(value: Any, *, limit: int = _DEFAULT_TRUNCATE_LIMIT) -> str:
    """Shorten long display text while preserving explicit unknown handling."""
    rendered = display_unknown(value)
    if rendered == UNKNOWN_LABEL or len(rendered) <= limit:
        return rendered
    if limit <= 3:
        return rendered[:limit]
    return rendered[: limit - 3].rstrip() + "..."


def format_audit_payload(payload: Any, *, limit: int = 120) -> str:
    """Serialize an audit payload deterministically for table display."""
    if payload is None:
        return "{}"
    try:
        serialized = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        serialized = str(payload)
    return truncate_text(serialized, limit=limit)


def _text_or_none(value: Any) -> str | None:
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned or None
    return None


__all__ = [
    "NOT_COMPUTED_LABEL",
    "NOT_MEASURED_LABEL",
    "UNKNOWN_LABEL",
    "display_unknown",
    "format_algorithm",
    "format_ambulance_status",
    "format_audit_payload",
    "format_breathing",
    "format_case_status",
    "format_confidence",
    "format_consciousness",
    "format_duration_ms",
    "format_flags",
    "format_hospital_status",
    "format_input_type",
    "format_minutes",
    "format_missing_fields",
    "format_number",
    "format_ratio_as_percent",
    "format_similarity",
    "format_timestamp",
    "truncate_text",
]
