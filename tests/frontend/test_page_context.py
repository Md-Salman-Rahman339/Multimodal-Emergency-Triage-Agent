"""Tests for page-context and runtime client resolution helpers."""

from __future__ import annotations

from typing import Any

from app.config import FrontendConfig
from app.utils.page_context import (
    apply_case_result_to_state,
    case_id_from_params,
    extract_case_summary,
    sync_case_detail_to_state,
)
from app.utils.runtime import (
    API_CLIENT_SESSION_KEY,
    resolve_api_client,
)
from app.utils.session import (
    CURRENT_CASE_ID_KEY,
    get_current_case_id,
    get_recent_cases,
)
from frontend_fakes import FakeTriageAPI


def test_case_id_from_params_handles_strings_lists_and_invalid_values() -> None:
    assert case_id_from_params({"case_id": "  case-1 "}) == "case-1"
    assert case_id_from_params({"case_id": ["case-2", "case-3"]}) == "case-2"
    assert case_id_from_params({"case_id": ["   "]}) is None
    assert case_id_from_params({"case_id": 123}) is None
    assert case_id_from_params({}) is None


def test_extract_case_summary_supports_result_and_detail_payloads() -> None:
    result_summary = extract_case_summary(
        {
            "case_id": "case-1",
            "status": "pending_review",
            "input_type": "text",
        }
    )
    assert result_summary == {
        "case_id": "case-1",
        "status": "pending_review",
        "input_type": "text",
        "created_at": None,
    }
    detail_summary = extract_case_summary(
        {
            "case": {
                "case_id": "case-2",
                "status": "approved",
                "input_type": "audio",
                "created_at": "2027-01-01T00:00:00Z",
            }
        }
    )
    assert detail_summary == {
        "case_id": "case-2",
        "status": "approved",
        "input_type": "audio",
        "created_at": "2027-01-01T00:00:00Z",
    }
    assert extract_case_summary(None) is None
    assert extract_case_summary({"case_id": "   "}) is None
    assert extract_case_summary({"status": "pending_review"}) is None


def test_apply_case_result_selects_case_and_records_recent_history() -> None:
    state: dict[str, Any] = {}
    summary = apply_case_result_to_state(
        state,
        {
            "case_id": " case-1 ",
            "status": "pending_review",
            "input_type": "text",
        },
    )
    assert summary is not None
    assert get_current_case_id(state) == "case-1"
    assert get_recent_cases(state) == [
        {
            "case_id": "case-1",
            "status": "pending_review",
            "input_type": "text",
            "created_at": None,
        }
    ]
    assert apply_case_result_to_state(state, {"status": "pending_review"}) is None
    assert get_current_case_id(state) == "case-1"


def test_sync_case_detail_refreshes_status_and_selection() -> None:
    state: dict[str, Any] = {CURRENT_CASE_ID_KEY: "case-old"}
    summary = sync_case_detail_to_state(
        state,
        {
            "case": {
                "case_id": "case-9",
                "status": "approved",
                "input_type": "audio",
                "created_at": "2027-01-01T00:00:00Z",
            }
        },
    )
    assert summary is not None
    assert summary["status"] == "approved"
    assert get_current_case_id(state) == "case-9"
    assert get_recent_cases(state)[0]["status"] == "approved"


def test_resolve_api_client_prefers_injected_fake_and_caches_owned_client() -> None:
    calls: list[str] = []

    def factory() -> FakeTriageAPI:
        calls.append("created")
        return FakeTriageAPI()

    injected = FakeTriageAPI()
    state: dict[str, Any] = {API_CLIENT_SESSION_KEY: injected}
    assert resolve_api_client(state, factory=factory) is injected
    assert calls == []

    owned_state: dict[str, Any] = {}
    first = resolve_api_client(owned_state, factory=factory)
    second = resolve_api_client(owned_state, factory=factory)
    assert first is second
    assert calls == ["created"]


def test_frontend_config_is_loaded_from_environment(monkeypatch: Any) -> None:
    from app.utils.runtime import get_frontend_config

    monkeypatch.setenv("API_BASE_URL", "https://triage.example.test/root/")
    monkeypatch.setenv("MAX_UPLOAD_MB", "8")
    config = get_frontend_config()
    assert config == FrontendConfig(
        api_base_url="https://triage.example.test/root",
        max_upload_mb=8,
    )
