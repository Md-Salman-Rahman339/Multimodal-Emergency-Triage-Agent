"""Tests for shared components and their pure helper functions."""

from __future__ import annotations

import math
from typing import Any

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.components.banner import format_api_error
from app.components.map_view import build_route_sequence_figure
from app.components.review_controls import (
    can_review_case,
    case_status,
    is_terminal_case,
    review_unavailable_reason,
    submit_review,
)
from app.components.tables import build_audit_rows, normalize_table_rows
from app.utils.charts import (
    build_ambulance_status_chart,
    build_case_status_chart,
    build_count_bar_figure,
    build_metric_bar_chart,
)
from app.utils.clients import APIError


def _case_detail(
    *,
    status: str | None = "pending_review",
    review: dict[str, Any] | None = None,
    recommendation_status: str | None = "pending_review",
) -> dict[str, Any]:
    detail: dict[str, Any] = {"case": {"case_id": "case-1", "status": status}}
    if recommendation_status is not None:
        detail["recommendation"] = {"status": recommendation_status}
    if review is not None:
        detail["review"] = review
    return detail


class _ReviewRecorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, str | None]] = []

    def approve(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append(("approve", case_id, reviewer, notes))
        return {"case_id": case_id, "status": "approved", "review": {}}

    def reject(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        self.calls.append(("reject", case_id, reviewer, notes))
        return {"case_id": case_id, "status": "rejected", "review": {}}


def test_format_api_error_includes_safe_details_and_correlation() -> None:
    error = APIError(
        status_code=404,
        code="not_found",
        message="Case not found.",
        details=[{"field": "case_id", "reason": "does not exist"}],
        correlation_id="cid-1",
    )
    rendered = format_api_error(error)
    assert "Backend request failed [404 not_found]: Case not found." in rendered
    assert "Details: case_id: does not exist" in rendered
    assert "Correlation ID: cid-1" in rendered


def test_format_api_error_handles_unreachable_errors() -> None:
    error = APIError(
        status_code=0,
        code="network_error",
        message="Could not reach the backend API.",
    )
    rendered = format_api_error(error)
    assert "Backend request failed [network_error]" in rendered
    assert "Correlation ID" not in rendered
    assert error.is_unreachable is True


def test_normalize_table_rows_marks_missing_values_unknown() -> None:
    rows = [{"case_id": "case-1", "status": None}, {"case_id": "case-2"}]
    normalized = normalize_table_rows(
        rows,
        columns={"case_id": "Case", "status": "Status"},
    )
    assert normalized == [
        {"case_id": "case-1", "status": "Unknown"},
        {"case_id": "case-2", "status": "Unknown"},
    ]
    assert rows[0]["status"] is None


def test_normalize_table_rows_empty_input() -> None:
    assert normalize_table_rows([]) == []


def test_build_audit_rows_formats_timestamps_and_payloads() -> None:
    rows = build_audit_rows(
        [
            {
                "seq": 3,
                "created_at": "2027-01-01T12:00:00Z",
                "event_type": "fields_updated",
                "actor": "operator:op-1",
                "payload": {"b": 1, "a": 2},
                "correlation_id": None,
            },
            "not-a-dict",
        ]
    )
    assert len(rows) == 1
    row = rows[0]
    assert row["seq"] == "3"
    assert row["created_at"] == "2027-01-01 12:00:00 UTC"
    assert row["event_type"] == "fields_updated"
    assert row["actor"] == "operator:op-1"
    assert row["payload"] == '{"a": 2, "b": 1}'
    assert row["correlation_id"] == "Unknown"


def test_route_sequence_figure_requires_nodes_and_orders_steps() -> None:
    assert build_route_sequence_figure([]) is None
    figure = build_route_sequence_figure(["n1", "n2", "n3"])
    assert figure is not None
    trace = figure.data[0]
    assert list(trace.x) == [1, 2, 3]
    assert list(trace.text) == ["n1", "n2", "n3"]
    assert trace.type == "scatter"


def test_case_and_ambulance_status_charts_use_known_order() -> None:
    case_chart = build_case_status_chart(
        {"approved": 2, "pending_review": 3, "received": 1}
    )
    assert case_chart is not None
    assert list(case_chart.data[0].x) == [
        "Received",
        "Pending review",
        "Approved",
    ]
    assert list(case_chart.data[0].y) == [1, 3, 2]
    assert build_case_status_chart({}) is None

    ambulance_chart = build_ambulance_status_chart(
        {"offline": 1, "available": 4, "busy": 2}
    )
    assert ambulance_chart is not None
    assert list(ambulance_chart.data[0].x) == ["Available", "Busy", "Offline"]
    assert list(ambulance_chart.data[0].y) == [4, 2, 1]
    assert build_ambulance_status_chart({}) is None


def test_metric_bar_chart_filters_non_numeric_and_non_finite_values() -> None:
    chart = build_metric_bar_chart(
        {
            "wer": 0.42,
            "ignored_bool": True,
            "ignored_text": "not measured",
            "ignored_nan": math.nan,
            "precision": 0.8,
        },
        title="Measured metrics",
    )
    assert chart is not None
    assert list(chart.data[0].x) == ["wer", "precision"]
    assert list(chart.data[0].y) == [0.42, 0.8]
    assert build_metric_bar_chart({}, title="Empty") is None
    assert build_count_bar_figure([], [], title="Empty") is None


def test_review_controls_only_allow_pending_review_cases() -> None:
    detail = _case_detail()
    assert can_review_case(detail) is True
    assert review_unavailable_reason(detail) is None
    assert is_terminal_case(detail) is False

    approved = _case_detail(status="approved")
    assert is_terminal_case(approved) is True
    assert can_review_case(approved) is False
    assert "terminal" in (review_unavailable_reason(approved) or "")

    received = _case_detail(status="received")
    assert can_review_case(received) is False
    assert "pending_review" in (review_unavailable_reason(received) or "")

    already_reviewed = _case_detail(review={"decision": "approved"})
    assert can_review_case(already_reviewed) is False
    assert "already" in (review_unavailable_reason(already_reviewed) or "")

    no_recommendation = _case_detail(recommendation_status=None)
    assert can_review_case(no_recommendation) is False
    assert "No recommendation" in (review_unavailable_reason(no_recommendation) or "")

    draft_recommendation = _case_detail(recommendation_status="draft")
    assert can_review_case(draft_recommendation) is False
    assert "not pending review" in (
        review_unavailable_reason(draft_recommendation) or ""
    )


def test_case_status_helpers_handle_missing_payloads() -> None:
    assert case_status({}) is None
    assert is_terminal_case({}) is False
    assert can_review_case({}) is False


def test_submit_review_validates_and_forwards_to_allowlisted_action() -> None:
    api = _ReviewRecorder()
    approved = submit_review(
        api,  # type: ignore[arg-type]
        case_id="case-1",
        action="approve",
        reviewer="  reviewer-1 ",
        notes="  consistent draft ",
    )
    assert approved["status"] == "approved"
    rejected = submit_review(
        api,  # type: ignore[arg-type]
        case_id="case-1",
        action="reject",
        reviewer="reviewer-1",
        notes="   ",
    )
    assert rejected["status"] == "rejected"
    assert api.calls == [
        ("approve", "case-1", "reviewer-1", "consistent draft"),
        ("reject", "case-1", "reviewer-1", None),
    ]


def test_submit_review_rejects_missing_reviewer_and_unknown_action() -> None:
    api = _ReviewRecorder()
    with pytest.raises(ValueError, match="Reviewer is required"):
        submit_review(
            api,  # type: ignore[arg-type]
            case_id="case-1",
            action="approve",
            reviewer="   ",
        )
    with pytest.raises(ValueError, match="Unsupported review action"):
        submit_review(
            api,  # type: ignore[arg-type]
            case_id="case-1",
            action="delete",
            reviewer="reviewer-1",
        )
    assert api.calls == []
