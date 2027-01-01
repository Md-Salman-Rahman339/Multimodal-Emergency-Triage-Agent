"""Tests for evaluation summary helpers and the AI Evaluation Dashboard page."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.utils.clients import APIError
from app.utils.evaluation_views import (
    METRIC_GROUP_DEFINITIONS,
    build_evaluation_overview,
    build_run_metadata_rows,
    extract_metric_groups,
    format_metric_value,
    is_not_measured,
)
from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

PAGE_PATH = (
    Path(__file__).resolve().parents[2] / "app" / "pages" / "6_Evaluation_Dashboard.py"
)


def _measured_summary() -> dict[str, Any]:
    return {
        "status": "measured",
        "run_id": "run-001",
        "run_date": "2027-01-01",
        "config": "synthetic-dev",
        "sample_size": 12,
        "metrics": {
            "wer": 0.42,
            "extraction": {
                "precision": 0.8,
                "recall": 0.7,
                "f1": 0.75,
            },
            "retrieval_precision_at_k": 0.66,
            "tool_call_accuracy": 0.91,
            "tool_call_invalid_rate": 0.0,
            "routing": {
                "astar": {"cost_min": 4.2, "explored": 3},
                "dijkstra": {"cost_min": 4.2, "explored": 4},
            },
            "latency_p50_ms": 120.0,
            "latency_p95_ms": 300.0,
            "safety_failures": 0,
            "custom_hits": 5,
        },
    }


def test_not_measured_states_are_detected() -> None:
    assert is_not_measured(None) is True
    assert is_not_measured({}) is True
    assert is_not_measured({"status": "not_measured", "metrics": None}) is True
    assert is_not_measured({"status": "measured", "metrics": None}) is True
    assert is_not_measured({"status": "measured", "metrics": {}}) is True
    assert is_not_measured({"status": "measured", "metrics": {"wer": 0.4}}) is False


def test_format_metric_value_never_fabricates_values() -> None:
    assert format_metric_value(None) == "Unknown"
    assert format_metric_value(True) == "Yes"
    assert format_metric_value(False) == "No"
    assert format_metric_value(7) == "7"
    assert format_metric_value(0.5) == "0.5"
    assert format_metric_value(0.12345) == "0.1235"
    assert format_metric_value(0.0) == "0"
    assert format_metric_value(math.nan) == "Unknown"
    assert format_metric_value(math.inf) == "Unknown"
    assert format_metric_value("  ") == "Unknown"
    assert format_metric_value(["a", 2]) == "a, 2"
    assert format_metric_value({"b": 1, "a": 2}) == '{"a": 2, "b": 1}'


def test_run_metadata_rows_include_required_fields_and_unknowns() -> None:
    metadata = build_run_metadata_rows(_measured_summary())
    by_field = {row["field"]: row["value"] for row in metadata}
    assert by_field["Run ID"] == "run-001"
    assert by_field["Run date"] == "2027-01-01"
    assert by_field["Config"] == "synthetic-dev"
    assert by_field["Sample size"] == "12"
    sparse = build_run_metadata_rows({"status": "measured", "metrics": {"wer": 0.5}})
    sparse_by_field = {row["field"]: row["value"] for row in sparse}
    assert sparse_by_field == {
        "Run ID": "Unknown",
        "Run date": "Unknown",
        "Config": "Unknown",
        "Sample size": "Unknown",
    }


def test_extract_metric_groups_maps_payload_keys_once() -> None:
    groups = extract_metric_groups(_measured_summary())
    by_key = {group["key"]: group for group in groups}
    assert set(by_key) == {
        "wer",
        "extraction",
        "retrieval",
        "agent",
        "routing",
        "latency",
        "safety",
        "other",
    }
    assert by_key["wer"]["rows"] == [{"metric": "wer", "value": "0.42", "raw": 0.42}]
    extraction_metrics = [row["metric"] for row in by_key["extraction"]["rows"]]
    assert extraction_metrics == [
        "extraction.f1",
        "extraction.precision",
        "extraction.recall",
    ]
    retrieval_metrics = [row["metric"] for row in by_key["retrieval"]["rows"]]
    assert retrieval_metrics == ["retrieval_precision_at_k"]
    agent_metrics = [row["metric"] for row in by_key["agent"]["rows"]]
    assert agent_metrics == ["tool_call_accuracy", "tool_call_invalid_rate"]
    routing_metrics = [row["metric"] for row in by_key["routing"]["rows"]]
    assert routing_metrics == [
        "routing.astar.cost_min",
        "routing.astar.explored",
        "routing.dijkstra.cost_min",
        "routing.dijkstra.explored",
    ]
    assert [row["metric"] for row in by_key["latency"]["rows"]] == [
        "latency_p50_ms",
        "latency_p95_ms",
    ]
    assert [row["metric"] for row in by_key["safety"]["rows"]] == ["safety_failures"]
    assert by_key["other"]["rows"] == [
        {"metric": "custom_hits", "value": "5", "raw": 5}
    ]
    total_rows = sum(len(group["rows"]) for group in groups)
    assert total_rows == 15


def test_evaluation_overview_and_empty_groups() -> None:
    empty = build_evaluation_overview({"status": "not_measured", "metrics": None})
    assert empty["not_measured"] is True
    assert empty["metadata_rows"] == []
    assert len(empty["groups"]) == len(METRIC_GROUP_DEFINITIONS)
    assert all(group["rows"] == [] for group in empty["groups"])
    assert empty["has_any_metrics"] is False
    measured = build_evaluation_overview(_measured_summary())
    assert measured["not_measured"] is False
    assert measured["has_any_metrics"] is True
    assert measured["status"] == "measured"
    assert {row["field"]: row["value"] for row in measured["metadata_rows"]}[
        "Run ID"
    ] == "run-001"


def test_evaluation_page_shows_not_yet_measured_without_artifacts() -> None:
    fake = FakeTriageAPI()
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    assert not app.exception
    assert app.title[0].value == "AI Evaluation Dashboard"
    assert any("Not yet measured" in item.value for item in app.info)
    frame = app.dataframe[0].value
    assert set(frame["Status"]) == {"Not yet measured"}
    assert len(frame.index) == len(METRIC_GROUP_DEFINITIONS)
    assert len(app.get("plotly_chart")) == 0


def test_evaluation_page_renders_only_measured_payload_values() -> None:
    fake = FakeTriageAPI()
    fake.evaluation_summary_payload = _measured_summary()
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    assert not app.exception
    assert any("run-001" in str(frame.value) for frame in app.dataframe)
    assert any("0.42" in str(frame.value) for frame in app.dataframe)
    assert len(app.get("plotly_chart")) >= 1


def test_evaluation_page_measured_summary_missing_metadata_shows_unknown() -> None:
    fake = FakeTriageAPI()
    fake.evaluation_summary_payload = {
        "status": "measured",
        "metrics": {"wer": 0.5},
    }
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    assert not app.exception
    metadata_frame = app.dataframe[0].value
    by_field = dict(zip(metadata_frame["Field"], metadata_frame["Value"], strict=True))
    assert by_field["Run ID"] == "Unknown"
    assert by_field["Sample size"] == "Unknown"


def test_evaluation_page_renders_safe_503_error() -> None:
    class _FailingAPI(FakeTriageAPI):
        def evaluation_summary(self) -> dict[str, Any]:
            raise APIError(
                status_code=503,
                code="service_unavailable",
                message="Evaluation summary is unavailable",
                correlation_id="cid-eval",
            )

    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = _FailingAPI()
    app.run()
    assert not app.exception
    assert any("Evaluation summary is unavailable" in item.value for item in app.error)
    assert any("cid-eval" in item.value for item in app.error)
    assert len(app.dataframe) == 0
