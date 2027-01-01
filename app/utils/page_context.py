"""Shared page context helpers for case selection and query-string sync."""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from typing import Any

from app.utils.session import (
    get_current_case_id,
    get_operator_id,
    initialize_session_state,
    record_recent_case,
    set_current_case_id,
)


def _clean_string(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned or None


def case_id_from_params(params: Mapping[str, Any]) -> str | None:
    """Extract a clean case ID from Streamlit query parameters."""
    raw = params.get("case_id")
    if isinstance(raw, str):
        return _clean_string(raw)
    if isinstance(raw, (list, tuple)) and raw:
        return _clean_string(raw[0])
    return None


def extract_case_summary(payload: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Extract a case summary from a result or case-detail API payload."""
    if not isinstance(payload, Mapping):
        return None
    source: Mapping[str, Any] = payload
    nested_case = payload.get("case")
    if isinstance(nested_case, Mapping):
        source = nested_case
    case_id = _clean_string(source.get("case_id"))
    if case_id is None:
        return None
    return {
        "case_id": case_id,
        "status": _clean_string(source.get("status")),
        "input_type": _clean_string(source.get("input_type")),
        "created_at": _clean_string(source.get("created_at")),
    }


def apply_case_result_to_state(
    state: MutableMapping[str, Any],
    result: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Select a newly returned case and record it in session history."""
    summary = extract_case_summary(result)
    if summary is None:
        return None
    set_current_case_id(state, summary["case_id"])
    record_recent_case(
        state,
        case_id=summary["case_id"],
        status=summary["status"],
        input_type=summary["input_type"],
        created_at=summary["created_at"],
    )
    return summary


def sync_case_detail_to_state(
    state: MutableMapping[str, Any],
    case_detail: Mapping[str, Any] | None,
) -> dict[str, Any] | None:
    """Refresh the selected case and session history from fresh detail data."""
    summary = extract_case_summary(case_detail)
    if summary is None:
        return None
    set_current_case_id(state, summary["case_id"])
    record_recent_case(
        state,
        case_id=summary["case_id"],
        status=summary["status"],
        input_type=summary["input_type"],
        created_at=summary["created_at"],
    )
    return summary


def _current_query_case_id() -> str | None:
    import streamlit as st

    return case_id_from_params(st.query_params)


def _write_query_case_id(case_id: str) -> None:
    import streamlit as st

    st.query_params["case_id"] = case_id


def initialize_page_context() -> None:
    """Initialize session state for a page that may be run directly in tests."""
    import streamlit as st

    initialize_session_state(
        st.session_state,
        query_case_id=_current_query_case_id(),
    )


def current_operator_id() -> str:
    """Return the operator ID for the current Streamlit session."""
    import streamlit as st

    return get_operator_id(st.session_state)


def selected_case_id() -> str | None:
    """Return the currently selected case ID for the current session."""
    import streamlit as st

    return get_current_case_id(st.session_state)


def apply_case_result(result: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Select a case returned by an API call and sync query-string context."""
    import streamlit as st

    summary = apply_case_result_to_state(st.session_state, result)
    if summary is not None:
        _write_query_case_id(summary["case_id"])
    return summary


def sync_case_detail(case_detail: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """Refresh session context from a freshly fetched case detail payload."""
    import streamlit as st

    summary = sync_case_detail_to_state(st.session_state, case_detail)
    if summary is not None:
        _write_query_case_id(summary["case_id"])
    return summary


__all__ = [
    "apply_case_result",
    "apply_case_result_to_state",
    "case_id_from_params",
    "current_operator_id",
    "extract_case_summary",
    "initialize_page_context",
    "selected_case_id",
    "sync_case_detail",
    "sync_case_detail_to_state",
]
