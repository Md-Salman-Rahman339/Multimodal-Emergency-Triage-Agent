"""Presentation-only session-state helpers for the Streamlit dashboard.

Only operator context (operator ID, selected case ID, and a small list of
session-recent case summaries populated from real API responses) belongs here.
Case data itself lives in the backend, and no secrets or raw API payloads are
stored in session state.
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

OPERATOR_ID_KEY = "operator_id"
CURRENT_CASE_ID_KEY = "current_case_id"
RECENT_CASES_KEY = "recent_cases"
DEFAULT_OPERATOR_ID = "operator"
MAX_RECENT_CASES = 20
_RECENT_CASE_FIELDS = ("case_id", "status", "input_type", "created_at")


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def initialize_session_state(
    state: MutableMapping[str, Any],
    *,
    query_case_id: str | None = None,
) -> None:
    """Initialize missing session keys and optionally apply a query case ID."""
    state.setdefault(OPERATOR_ID_KEY, DEFAULT_OPERATOR_ID)
    state.setdefault(CURRENT_CASE_ID_KEY, None)
    existing_recent = state.get(RECENT_CASES_KEY)
    if not isinstance(existing_recent, list):
        state[RECENT_CASES_KEY] = []
    resolve_case_id_from_query(state, query_case_id)


def get_operator_id(state: MutableMapping[str, Any]) -> str:
    """Return the current operator identifier or the safe default."""
    cleaned = _clean_text(state.get(OPERATOR_ID_KEY))
    return cleaned or DEFAULT_OPERATOR_ID


def set_operator_id(state: MutableMapping[str, Any], operator_id: str | None) -> str:
    """Store a cleaned operator identifier and return the effective value."""
    cleaned = _clean_text(operator_id) or DEFAULT_OPERATOR_ID
    state[OPERATOR_ID_KEY] = cleaned
    return cleaned


def get_current_case_id(state: MutableMapping[str, Any]) -> str | None:
    """Return the currently selected case ID if present."""
    return _clean_text(state.get(CURRENT_CASE_ID_KEY))


def set_current_case_id(
    state: MutableMapping[str, Any],
    case_id: str | None,
) -> str | None:
    """Select a case for all pages, or clear the selection when empty."""
    cleaned = _clean_text(case_id)
    state[CURRENT_CASE_ID_KEY] = cleaned
    return cleaned


def clear_current_case(state: MutableMapping[str, Any]) -> None:
    """Clear the selected case from session state."""
    state[CURRENT_CASE_ID_KEY] = None


def resolve_case_id_from_query(
    state: MutableMapping[str, Any],
    query_case_id: str | None,
) -> str | None:
    """Apply a non-empty query-string case ID, keeping existing context else."""
    cleaned = _clean_text(query_case_id)
    if cleaned is not None:
        state[CURRENT_CASE_ID_KEY] = cleaned
        return cleaned
    return get_current_case_id(state)


def record_recent_case(
    state: MutableMapping[str, Any],
    *,
    case_id: str,
    status: str | None = None,
    input_type: str | None = None,
    created_at: str | None = None,
) -> dict[str, Any] | None:
    """Store a safe session-history summary for a case returned by the API."""
    cleaned_id = _clean_text(case_id)
    if cleaned_id is None:
        return None
    entry: dict[str, Any] = {
        "case_id": cleaned_id,
        "status": _clean_text(status),
        "input_type": _clean_text(input_type),
        "created_at": _clean_text(created_at),
    }
    existing = get_recent_cases(state)
    updated = [entry, *[item for item in existing if item["case_id"] != cleaned_id]]
    state[RECENT_CASES_KEY] = updated[:MAX_RECENT_CASES]
    return dict(entry)


def update_recent_case_status(
    state: MutableMapping[str, Any],
    case_id: str,
    status: str | None,
) -> None:
    """Refresh the stored status of one session-recent case after API changes."""
    cleaned_id = _clean_text(case_id)
    if cleaned_id is None:
        return
    cleaned_status = _clean_text(status)
    raw_entries = state.get(RECENT_CASES_KEY)
    if not isinstance(raw_entries, list):
        return
    changed = False
    for raw in raw_entries:
        if not isinstance(raw, dict):
            continue
        if _clean_text(raw.get("case_id")) == cleaned_id:
            raw["status"] = cleaned_status
            changed = True
    if changed:
        state[RECENT_CASES_KEY] = get_recent_cases(state)


def get_recent_cases(state: MutableMapping[str, Any]) -> list[dict[str, Any]]:
    """Return defensive copies of session-recent case summaries."""
    raw_entries = state.get(RECENT_CASES_KEY)
    if not isinstance(raw_entries, list):
        return []
    entries: list[dict[str, Any]] = []
    for raw in raw_entries:
        if not isinstance(raw, dict):
            continue
        case_id = _clean_text(raw.get("case_id"))
        if case_id is None:
            continue
        entries.append(
            {
                field: (case_id if field == "case_id" else _clean_text(raw.get(field)))
                for field in _RECENT_CASE_FIELDS
            }
        )
    return entries


__all__ = [
    "CURRENT_CASE_ID_KEY",
    "DEFAULT_OPERATOR_ID",
    "MAX_RECENT_CASES",
    "OPERATOR_ID_KEY",
    "RECENT_CASES_KEY",
    "clear_current_case",
    "get_current_case_id",
    "get_operator_id",
    "get_recent_cases",
    "initialize_session_state",
    "record_recent_case",
    "resolve_case_id_from_query",
    "set_current_case_id",
    "set_operator_id",
    "update_recent_case_status",
]
