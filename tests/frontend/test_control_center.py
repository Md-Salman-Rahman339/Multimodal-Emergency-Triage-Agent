"""Tests for control center helpers and the Emergency Control Center page."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.utils.clients import APIError
from app.utils.control_center import (
    build_control_center_overview,
    build_recent_case_rows,
    count_statuses,
    pending_review_count,
    selected_case_flags,
    session_case_status_counts,
    summarize_ambulances,
    summarize_hospitals,
)
from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

PAGE_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "pages"
    / "1_Emergency_Control_Center.py"
)


def test_status_count_helpers_ignore_invalid_rows() -> None:
    rows: list[dict[str, Any]] = [
        {"status": "available"},
        {"status": "available"},
        {"status": "busy"},
        {"status": "   "},
        {},
        "not-a-dict",  # type: ignore[list-item]
    ]
    assert count_statuses(rows) == {"available": 2, "busy": 1}
    assert session_case_status_counts(
        [
            {"status": "pending_review"},
            {"status": "approved"},
            {"status": "pending_review"},
        ]
    ) == {"pending_review": 2, "approved": 1}
    assert (
        pending_review_count([{"status": "pending_review"}, {"status": "approved"}])
        == 1
    )


def test_resource_summaries_reflect_api_payloads() -> None:
    ambulances = [
        {"status": "available"},
        {"status": "busy"},
        {"status": "available"},
    ]
    ambulance_summary = summarize_ambulances(ambulances)
    assert ambulance_summary == {
        "total": 3,
        "available": 2,
        "status_counts": {"available": 2, "busy": 1},
    }
    hospitals = [
        {"status": "open", "ed_active": True},
        {"status": "open", "ed_active": False},
        {"status": "closed", "ed_active": False},
    ]
    hospital_summary = summarize_hospitals(hospitals)
    assert hospital_summary == {
        "total": 3,
        "open": 2,
        "ed_active_open": 1,
        "status_counts": {"open": 2, "closed": 1},
    }


def test_recent_case_rows_and_flags_are_safe() -> None:
    rows = build_recent_case_rows(
        [
            {
                "case_id": "case-1",
                "status": "pending_review",
                "input_type": "audio",
                "created_at": "2027-01-01T00:00:00Z",
            },
            {"case_id": "   "},
            "bad",
        ]
    )
    assert rows == [
        {
            "case_id": "case-1",
            "status": "Pending review",
            "input_type": "Audio",
            "created_at": "2027-01-01 00:00:00 UTC",
        }
    ]
    assert selected_case_flags(None) == []
    assert selected_case_flags({"flags": ["requires_review", 7]}) == [
        "requires_review",
        "7",
    ]
    assert selected_case_flags({"flags": "not-a-list"}) == []


def test_control_center_overview_aggregates_all_sources() -> None:
    overview = build_control_center_overview(
        recent_cases=[
            {
                "case_id": "case-1",
                "status": "pending_review",
                "input_type": "text",
                "created_at": None,
            }
        ],
        ambulances=[{"status": "available"}, {"status": "busy"}],
        hospitals=[{"status": "open", "ed_active": True}],
        case_detail={"flags": ["requires_review"]},
    )
    assert overview["total_session_cases"] == 1
    assert overview["pending_review_cases"] == 1
    assert overview["available_ambulances"] == 1
    assert overview["open_hospitals"] == 1
    assert overview["selected_case_flags"] == ["requires_review"]
    assert overview["case_status_counts"] == {"pending_review": 1}


def test_control_center_page_renders_empty_session_state() -> None:
    fake = FakeTriageAPI()
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    assert not app.exception
    assert app.title[0].value == "Emergency Control Center"
    metric_values = {metric.label: metric.value for metric in app.metric}
    assert metric_values["Session cases"] == "0"
    assert metric_values["Available ambulances"] == "1"
    assert metric_values["Open hospitals"] == "2"
    assert metric_values["Selected case flags"] == "Unknown"
    assert any("No session cases yet" in item.value for item in app.info)


def test_control_center_page_shows_selected_case_and_audit() -> None:
    fake = FakeTriageAPI()
    result = fake.post_text("Synthetic emergency text", operator_id="op-1")
    case_id = str(result["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.session_state["recent_cases"] = [
        {
            "case_id": case_id,
            "status": "pending_review",
            "input_type": "text",
            "created_at": "2027-01-01T00:00:00Z",
        }
    ]
    app.run()
    assert not app.exception
    metric_values = {metric.label: metric.value for metric in app.metric}
    assert metric_values["Session cases"] == "1"
    assert metric_values["Pending review"] == "1"
    assert metric_values["Selected case flags"] == "1"
    assert len(app.dataframe) >= 2


def test_control_center_page_renders_safe_api_error() -> None:
    class _FailingAPI(FakeTriageAPI):
        def list_ambulances(self, status: str | None = None) -> dict[str, Any]:
            del status
            raise APIError(
                status_code=503,
                code="service_unavailable",
                message="Orchestrator integration is not configured",
                correlation_id="cid-503",
            )

    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = _FailingAPI()
    app.run()
    assert not app.exception
    assert any(
        "Orchestrator integration is not configured" in err.value for err in app.error
    )
    assert any("cid-503" in err.value for err in app.error)
