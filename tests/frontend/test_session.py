"""Tests for presentation-only session state helpers."""

from __future__ import annotations

from typing import Any

from app.utils.session import (
    CURRENT_CASE_ID_KEY,
    DEFAULT_OPERATOR_ID,
    MAX_RECENT_CASES,
    OPERATOR_ID_KEY,
    RECENT_CASES_KEY,
    clear_current_case,
    get_current_case_id,
    get_operator_id,
    get_recent_cases,
    initialize_session_state,
    record_recent_case,
    resolve_case_id_from_query,
    set_current_case_id,
    set_operator_id,
    update_recent_case_status,
)


def test_initialize_sets_defaults_without_overwriting_context() -> None:
    state: dict[str, Any] = {
        OPERATOR_ID_KEY: "op-existing",
        CURRENT_CASE_ID_KEY: "case-existing",
    }
    initialize_session_state(state)
    assert state[OPERATOR_ID_KEY] == "op-existing"
    assert state[CURRENT_CASE_ID_KEY] == "case-existing"
    assert state[RECENT_CASES_KEY] == []


def test_initialize_resolves_query_case_id_and_replaces_invalid_history() -> None:
    state: dict[str, Any] = {RECENT_CASES_KEY: "not-a-list"}
    initialize_session_state(state, query_case_id="  case-from-query  ")
    assert state[CURRENT_CASE_ID_KEY] == "case-from-query"
    assert state[RECENT_CASES_KEY] == []
    assert state[OPERATOR_ID_KEY] == DEFAULT_OPERATOR_ID


def test_operator_id_helpers_clean_and_default() -> None:
    state: dict[str, Any] = {}
    assert get_operator_id(state) == DEFAULT_OPERATOR_ID
    assert set_operator_id(state, "  op-7 ") == "op-7"
    assert get_operator_id(state) == "op-7"
    assert set_operator_id(state, "   ") == DEFAULT_OPERATOR_ID
    assert get_operator_id(state) == DEFAULT_OPERATOR_ID
    assert set_operator_id(state, None) == DEFAULT_OPERATOR_ID


def test_current_case_helpers_clean_and_clear() -> None:
    state: dict[str, Any] = {}
    assert get_current_case_id(state) is None
    assert set_current_case_id(state, "  case-1 ") == "case-1"
    assert get_current_case_id(state) == "case-1"
    clear_current_case(state)
    assert get_current_case_id(state) is None
    assert set_current_case_id(state, "  ") is None


def test_resolve_case_id_from_query_preserves_existing_when_query_empty() -> None:
    state: dict[str, Any] = {CURRENT_CASE_ID_KEY: "case-existing"}
    assert resolve_case_id_from_query(state, None) == "case-existing"
    assert resolve_case_id_from_query(state, "   ") == "case-existing"
    assert state[CURRENT_CASE_ID_KEY] == "case-existing"
    assert resolve_case_id_from_query(state, "case-new") == "case-new"
    assert state[CURRENT_CASE_ID_KEY] == "case-new"


def test_record_recent_case_deduplicates_and_keeps_newest_entry() -> None:
    state: dict[str, Any] = {}
    record_recent_case(
        state,
        case_id="case-1",
        status="processing",
        input_type="text",
        created_at="2027-01-01T00:00:00Z",
    )
    record_recent_case(
        state,
        case_id="case-2",
        status="pending_review",
        input_type="audio",
    )
    record_recent_case(
        state,
        case_id="case-1",
        status="pending_review",
        input_type="text",
        created_at="2027-01-01T00:05:00Z",
    )
    entries = get_recent_cases(state)
    assert [entry["case_id"] for entry in entries] == ["case-1", "case-2"]
    assert entries[0]["status"] == "pending_review"
    assert entries[0]["created_at"] == "2027-01-01T00:05:00Z"
    assert entries[1]["status"] == "pending_review"


def test_record_recent_case_caps_history_length() -> None:
    state: dict[str, Any] = {}
    for index in range(MAX_RECENT_CASES + 5):
        record_recent_case(state, case_id=f"case-{index}", status="received")
    entries = get_recent_cases(state)
    assert len(entries) == MAX_RECENT_CASES
    assert entries[0]["case_id"] == f"case-{MAX_RECENT_CASES + 4}"


def test_record_recent_case_ignores_invalid_case_ids() -> None:
    state: dict[str, Any] = {}
    assert record_recent_case(state, case_id="   ") is None
    assert get_recent_cases(state) == []


def test_get_recent_cases_returns_defensive_sanitized_copies() -> None:
    state: dict[str, Any] = {
        RECENT_CASES_KEY: [
            {"case_id": "case-1", "status": "pending_review", "extra": "ignored"},
            "bad-entry",
            {"case_id": "   "},
            {"status": "approved"},
        ]
    }
    entries = get_recent_cases(state)
    assert entries == [
        {
            "case_id": "case-1",
            "status": "pending_review",
            "input_type": None,
            "created_at": None,
        }
    ]
    entries[0]["status"] = "mutated"
    assert get_recent_cases(state)[0]["status"] == "pending_review"


def test_update_recent_case_status_updates_matching_entry_only() -> None:
    state: dict[str, Any] = {}
    record_recent_case(state, case_id="case-1", status="pending_review")
    record_recent_case(state, case_id="case-2", status="pending_review")
    update_recent_case_status(state, "case-1", "approved")
    by_id = {entry["case_id"]: entry for entry in get_recent_cases(state)}
    assert by_id["case-1"]["status"] == "approved"
    assert by_id["case-2"]["status"] == "pending_review"
    update_recent_case_status(state, "missing-case", "approved")
    update_recent_case_status(state, "  ", "approved")
