"""Pure helpers for the Patient Information Extraction form and field diffs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.utils.constants import (
    BREATHING_VALUES,
    CONSCIOUSNESS_VALUES,
    REPORTED_SYMPTOM_VOCABULARY,
    TERMINAL_CASE_STATUSES,
)
from app.utils.formatting import UNKNOWN_LABEL, format_confidence

EDITABLE_FIELD_ORDER = (
    "location_text",
    "location_node_id",
    "reported_symptoms",
    "age_years",
    "consciousness",
    "breathing",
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
    """Whether the case detail describes a terminal read-only case."""
    return case_status_from_detail(case_detail) in TERMINAL_CASE_STATUSES


def patient_fields_from_detail(
    case_detail: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Return the stored patient fields dict from case detail, or empty dict."""
    if not isinstance(case_detail, Mapping):
        return {}
    case = case_detail.get("case")
    if not isinstance(case, Mapping):
        return {}
    fields = case.get("patient_fields")
    return dict(fields) if isinstance(fields, Mapping) else {}


def symptom_options(current_symptoms: Sequence[str] | None = None) -> list[str]:
    """Build multiselect options from vocabulary plus any existing values."""
    existing = [
        str(item)
        for item in (current_symptoms or [])
        if isinstance(item, str) and item.strip()
    ]
    extras = sorted(set(existing) - set(REPORTED_SYMPTOM_VOCABULARY))
    return [*REPORTED_SYMPTOM_VOCABULARY, *extras]


def format_symptoms(value: Any) -> str:
    """Render a symptom list or explicit unknown text."""
    if not isinstance(value, list) or not value:
        return UNKNOWN_LABEL
    return ", ".join(str(item) for item in value)


def extraction_metadata(fields: Mapping[str, Any] | None) -> dict[str, str]:
    """Return display-only extraction metadata clearly marked uncalibrated."""
    source = fields if isinstance(fields, Mapping) else {}
    method = source.get("extraction_method")
    method_text = (
        str(method).strip()
        if isinstance(method, str) and method.strip()
        else UNKNOWN_LABEL
    )
    return {
        "extraction_method": method_text,
        "confidence": format_confidence(source.get("confidence")),
    }


def field_form_values(case_detail: Mapping[str, Any] | None) -> dict[str, Any]:
    """Convert stored patient fields into initial form values."""
    fields = patient_fields_from_detail(case_detail)
    symptoms = fields.get("reported_symptoms")
    symptom_list = (
        [str(item) for item in symptoms] if isinstance(symptoms, list) else []
    )
    age_raw = fields.get("age_years")
    age_value = (
        age_raw
        if isinstance(age_raw, int)
        and not isinstance(age_raw, bool)
        and 0 <= age_raw <= 120
        else None
    )
    consciousness = fields.get("consciousness")
    breathing = fields.get("breathing")
    location_text = fields.get("location_text")
    location_node_id = fields.get("location_node_id")
    return {
        "location_text": location_text if isinstance(location_text, str) else "",
        "location_node_id": (
            location_node_id if isinstance(location_node_id, str) else ""
        ),
        "reported_symptoms": symptom_list,
        "age_unknown": age_value is None,
        "age_years": age_value,
        "consciousness": (
            consciousness if consciousness in CONSCIOUSNESS_VALUES else "unknown"
        ),
        "breathing": breathing if breathing in BREATHING_VALUES else "unknown",
    }


def field_form_error(values: Mapping[str, Any]) -> str | None:
    """Validate submitted form values before calling the backend."""
    location_text = values.get("location_text")
    if isinstance(location_text, str) and len(location_text.strip()) > 300:
        return "Location text must be 300 characters or fewer."
    location_node_id = values.get("location_node_id")
    if isinstance(location_node_id, str) and len(location_node_id.strip()) > 100:
        return "Location node ID must be 100 characters or fewer."
    symptoms = values.get("reported_symptoms", [])
    if not isinstance(symptoms, list) or any(
        not isinstance(item, str) or not item.strip() or len(item.strip()) > 100
        for item in symptoms
    ):
        return "Reported symptoms must be non-empty values of 100 characters or fewer."
    age = values.get("age_years")
    if age is not None:
        if isinstance(age, bool) or not isinstance(age, int) or not 0 <= age <= 120:
            return "Age must be between 0 and 120 years, or marked unknown."
    if values.get("consciousness") not in CONSCIOUSNESS_VALUES:
        return "Consciousness must be one of the supported values."
    if values.get("breathing") not in BREATHING_VALUES:
        return "Breathing must be one of the supported values."
    return None


def _clean_optional_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def normalize_form_update(values: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize submitted values into API update values."""
    symptoms_raw = values.get("reported_symptoms", [])
    symptoms = (
        [str(item).strip() for item in symptoms_raw if str(item).strip()]
        if isinstance(symptoms_raw, list)
        else []
    )
    age_raw = values.get("age_years")
    age_value = (
        age_raw
        if isinstance(age_raw, int)
        and not isinstance(age_raw, bool)
        and 0 <= age_raw <= 120
        else None
    )
    return {
        "location_text": _clean_optional_text(values.get("location_text")),
        "location_node_id": _clean_optional_text(values.get("location_node_id")),
        "reported_symptoms": symptoms,
        "age_years": age_value,
        "consciousness": values.get("consciousness"),
        "breathing": values.get("breathing"),
    }


def compute_field_updates(
    current_fields: Mapping[str, Any] | None,
    form_values: Mapping[str, Any],
) -> dict[str, Any]:
    """Return only the fields that actually changed for a partial API update."""
    current = current_fields if isinstance(current_fields, Mapping) else {}
    normalized = normalize_form_update(form_values)
    current_normalized = normalize_form_update(
        {
            "location_text": current.get("location_text"),
            "location_node_id": current.get("location_node_id"),
            "reported_symptoms": current.get("reported_symptoms", []),
            "age_years": current.get("age_years"),
            "consciousness": current.get("consciousness", "unknown"),
            "breathing": current.get("breathing", "unknown"),
        }
    )
    updates: dict[str, Any] = {}
    for field_name in EDITABLE_FIELD_ORDER:
        if normalized[field_name] != current_normalized[field_name]:
            updates[field_name] = normalized[field_name]
    return updates


__all__ = [
    "EDITABLE_FIELD_ORDER",
    "case_status_from_detail",
    "compute_field_updates",
    "extraction_metadata",
    "field_form_error",
    "field_form_values",
    "format_symptoms",
    "is_terminal_detail",
    "normalize_form_update",
    "patient_fields_from_detail",
    "symptom_options",
]
