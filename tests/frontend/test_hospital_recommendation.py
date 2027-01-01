"""Tests for hospital display helpers and the Hospital Recommendation page."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.utils.clients import APIError
from app.utils.hospital_views import (
    build_citation_rows,
    build_excluded_hospital_rows,
    build_hospital_overview,
    build_hospital_rows,
    build_ranked_hospital_rows,
    build_recommendation_explanation,
    format_facilities,
    hospital_lookup,
)
from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

PAGE_PATH = (
    Path(__file__).resolve().parents[2]
    / "app"
    / "pages"
    / "5_Hospital_Recommendation.py"
)


def _hospitals() -> list[dict[str, Any]]:
    return [
        {
            "hospital_id": "hosp-001",
            "name": "Synthetic General",
            "node_id": "mirpur_11",
            "status": "open",
            "ed_active": True,
            "ed_beds_free": 6,
            "capacity": 20,
            "facilities": {"er_basic": True, "burn_unit": False},
        },
        {
            "hospital_id": "hosp-003",
            "name": "Synthetic Clinic",
            "node_id": "banani",
            "status": "diversion",
            "ed_active": True,
            "ed_beds_free": 0,
            "capacity": 12,
            "facilities": {},
        },
        {"name": "missing-id"},
    ]


def _detail() -> dict[str, Any]:
    return {
        "case": {"case_id": "case-1", "status": "pending_review"},
        "recommendation": {
            "recommendation_id": "rec-1",
            "status": "pending_review",
            "summary": "Synthetic recommendation",
            "selected_hospital_id": "hosp-001",
            "selected_ambulance_id": "amb-001",
            "reasons": ["reason one", "reason two"],
            "flags": ["requires_review"],
            "created_at": "2027-01-01T00:00:00Z",
            "updated_at": "2027-01-01T00:05:00Z",
        },
        "hospital_entries": [
            {
                "hospital_id": "hosp-002",
                "rank": 2,
                "estimated_cost_min": 5.2,
                "eligible": True,
                "reason": None,
            },
            {
                "hospital_id": "hosp-001",
                "rank": 1,
                "estimated_cost_min": 3.5,
                "eligible": True,
                "reason": "Open and reachable",
            },
            {
                "hospital_id": "hosp-003",
                "rank": 3,
                "estimated_cost_min": None,
                "eligible": False,
                "reason": "Hospital is on diversion",
            },
        ],
        "sources": [
            {
                "rank": 1,
                "chunk_id": "doc-001::c0001",
                "similarity_score": 0.82,
                "cited_text": "Synthetic protocol excerpt.",
            }
        ],
    }


def test_facility_and_hospital_rows_are_explicit() -> None:
    assert format_facilities(None) == "Unknown"
    assert format_facilities({}) == "Unknown"
    assert format_facilities({"er_basic": True, "burn_unit": False}) == (
        "burn_unit: No, er_basic: Yes"
    )
    lookup = hospital_lookup(_hospitals())
    assert set(lookup) == {"hosp-001", "hosp-003"}
    rows = build_hospital_rows(_hospitals())
    assert len(rows) == 2
    assert rows[0]["hospital_id"] == "hosp-001"
    assert rows[0]["status"] == "Open"
    assert rows[0]["ed_active"] == "Yes"
    assert rows[0]["facilities"] == "burn_unit: No, er_basic: Yes"
    assert rows[1]["status"] == "Diversion"
    assert rows[1]["facilities"] == "Unknown"


def test_ranked_and_excluded_rows_use_only_api_eligibility() -> None:
    ranked = build_ranked_hospital_rows(_detail(), _hospitals())
    assert [row["rank"] for row in ranked] == ["1", "2"]
    assert ranked[0]["hospital_id"] == "hosp-001"
    assert ranked[0]["name"] == "Synthetic General"
    assert ranked[0]["estimated_cost_min"] == "3.5 min"
    assert ranked[0]["reason"] == "Open and reachable"
    assert ranked[1]["name"] == "Unknown"
    assert ranked[1]["reason"] == "Unknown"

    excluded = build_excluded_hospital_rows(_detail(), _hospitals())
    assert len(excluded) == 1
    assert excluded[0]["hospital_id"] == "hosp-003"
    assert excluded[0]["reason"] == "Hospital is on diversion"

    odd_detail = {
        "hospital_entries": [
            {
                "hospital_id": "hosp-001",
                "rank": 1,
                "eligible": False,
                "reason": "API-provided exclusion reason",
            },
            {
                "hospital_id": "hosp-003",
                "rank": 2,
                "eligible": True,
                "reason": "API-provided eligibility",
            },
        ]
    }
    odd_ranked = build_ranked_hospital_rows(odd_detail, _hospitals())
    odd_excluded = build_excluded_hospital_rows(odd_detail, _hospitals())
    assert [row["hospital_id"] for row in odd_ranked] == ["hosp-003"]
    assert [row["hospital_id"] for row in odd_excluded] == ["hosp-001"]
    assert odd_excluded[0]["reason"] == "API-provided exclusion reason"


def test_citations_explanation_and_overview() -> None:
    citations = build_citation_rows(_detail())
    assert citations == [
        {
            "rank": "1",
            "chunk_id": "doc-001::c0001",
            "similarity": "0.820",
            "cited_text": "Synthetic protocol excerpt.",
        }
    ]
    assert build_citation_rows({}) == []
    explanation = build_recommendation_explanation(_detail())
    assert explanation["summary"] == "Synthetic recommendation"
    assert explanation["reasons"] == "reason one; reason two"
    assert explanation["selected_hospital_id"] == "hosp-001"
    assert explanation["created_at"] == "2027-01-01 00:00:00 UTC"
    assert build_recommendation_explanation(None) == {}
    overview = build_hospital_overview(_detail(), _hospitals())
    assert overview["has_recommendation"] is True
    assert overview["has_hospital_entries"] is True
    assert overview["has_ranked"] is True
    assert overview["has_excluded"] is True
    assert len(overview["hospital_rows"]) == 2


def test_hospital_page_requires_selected_case() -> None:
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = FakeTriageAPI()
    app.run()
    assert not app.exception
    assert app.title[0].value == "Hospital Recommendation"
    assert any("No case selected" in item.value for item in app.info)


def test_hospital_page_shows_ranking_exclusions_and_review_form() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    labels = {button.label for button in app.button}
    assert "Approve recommendation" in labels
    assert "Reject recommendation" in labels
    assert "Recompute recommendation" in labels
    assert len(app.dataframe) >= 4
    assert any("Synthetic fake recommendation draft." in m.value for m in app.markdown)


def test_hospital_page_approval_flow_records_decision_and_read_only_state() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    approve_button = next(
        button for button in app.button if button.label == "Approve recommendation"
    )
    approve_button.click()
    app.run()
    assert not app.exception
    assert any(call[0] == "approve" for call in fake.calls)
    assert fake.cases[case_id]["case"]["status"] == "approved"
    assert not any(button.label == "Approve recommendation" for button in app.button)
    assert any("Read-only case" in item.value for item in app.info)


def test_hospital_page_rejection_flow_records_decision() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    reject_button = next(
        button for button in app.button if button.label == "Reject recommendation"
    )
    reject_button.click()
    app.run()
    assert not app.exception
    assert any(call[0] == "reject" for call in fake.calls)
    assert fake.cases[case_id]["case"]["status"] == "rejected"
    assert not any(button.label == "Reject recommendation" for button in app.button)


def test_hospital_page_terminal_case_is_read_only() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    fake.approve(case_id, "reviewer-1", "Approved for test")
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert any("Read-only case" in item.value for item in app.info)
    assert not any(
        button.label in {"Approve recommendation", "Reject recommendation"}
        for button in app.button
    )
    assert any("Approved" in item.value for item in app.markdown)


def test_hospital_page_conflict_error_is_shown_safely() -> None:
    class _ConflictAPI(FakeTriageAPI):
        def approve(
            self,
            case_id: str,
            reviewer: str,
            notes: str | None = None,
        ) -> dict[str, Any]:
            del case_id, reviewer, notes
            raise APIError(
                status_code=409,
                code="conflict",
                message="Case already has a review decision",
                correlation_id="cid-409",
            )

    fake = _ConflictAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    approve_button = next(
        button for button in app.button if button.label == "Approve recommendation"
    )
    approve_button.click()
    app.run()
    assert not app.exception
    assert any("Case already has a review decision" in item.value for item in app.error)
    assert any("cid-409" in item.value for item in app.error)
    assert any("already has a review decision" in item.value for item in app.info)


def test_hospital_page_recompute_action_and_api_error() -> None:
    fake = FakeTriageAPI()
    case_id = str(fake.post_text("Synthetic emergency text")["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    recompute = next(
        button for button in app.button if button.label == "Recompute recommendation"
    )
    recompute.click().run()
    assert not app.exception
    assert any(call[:2] == ("post_recommendation", case_id) for call in fake.calls)
    assert any("Recommendation recomputed" in item.value for item in app.success)

    class _FailingAPI(FakeTriageAPI):
        def list_hospitals(self) -> dict[str, Any]:
            raise APIError(
                status_code=503,
                code="service_unavailable",
                message="Orchestrator integration is not configured",
                correlation_id="cid-hospital",
            )

    failing = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    failing.session_state["api_client"] = _FailingAPI()
    failing.session_state["current_case_id"] = "case-1"
    failing.run()
    assert not failing.exception
    assert any("cid-hospital" in item.value for item in failing.error)
