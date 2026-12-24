"""API tests for human approval and rejection review endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from fakes import TestBackend
from triage.core.enums import CaseStatus, InputType
from triage.core.models import CaseRecord
from triage.storage.db import utc_now

TEXT = "Synthetic emergency description for review API tests."


def _create_pending_case(client: TestClient) -> str:
    response = client.post("/api/emergency/text", json={"text": TEXT})
    assert response.status_code == 201, response.text
    return str(response.json()["case_id"])


def test_approve_updates_case_recommendation_review_and_audit(
    client: TestClient, backend: TestBackend
) -> None:
    case_id = _create_pending_case(client)

    response = client.post(
        f"/api/reviews/{case_id}/approve",
        json={"reviewer": "op-demo", "notes": "Reviewed synthetic draft."},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["case_id"] == case_id
    assert body["status"] == "approved"
    assert body["review"]["decision"] == "approved"
    assert body["review"]["reviewer"] == "op-demo"
    assert body["review"]["notes"] == "Reviewed synthetic draft."
    assert body["review"]["review_id"]
    assert body["review"]["decided_at"]

    detail = client.get(f"/api/emergency/{case_id}").json()
    assert detail["case"]["status"] == "approved"
    assert detail["recommendation"]["status"] == "approved"
    assert detail["review"]["review_id"] == body["review"]["review_id"]
    assert detail["requires_human_review"] is False
    assert detail["audit_events"][-1]["event_type"] == "review_approved"
    assert detail["audit_events"][-1]["actor"] == "operator:op-demo"
    assert [event["seq"] for event in detail["audit_events"]] == list(
        range(1, len(detail["audit_events"]) + 1)
    )

    second = client.post(
        f"/api/reviews/{case_id}/reject", json={"reviewer": "op-other"}
    )
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "conflict"
    assert backend.reviews.get_for_case(case_id) is not None
    assert backend.reviews.get_for_case(case_id).decision.value == "approved"


def test_reject_updates_state_and_records_rejection_audit(
    client: TestClient,
) -> None:
    case_id = _create_pending_case(client)

    response = client.post(
        f"/api/reviews/{case_id}/reject",
        json={"reviewer": "op-demo", "notes": "Synthetic rejection reason."},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "rejected"
    assert body["review"]["decision"] == "rejected"

    detail = client.get(f"/api/emergency/{case_id}").json()
    assert detail["case"]["status"] == "rejected"
    assert detail["recommendation"]["status"] == "rejected"
    assert detail["audit_events"][-1]["event_type"] == "review_rejected"
    assert detail["audit_events"][-1]["actor"] == "operator:op-demo"
    assert detail["requires_human_review"] is False


def test_terminal_cases_reject_edits_and_recompute(
    client: TestClient,
) -> None:
    case_id = _create_pending_case(client)
    approved = client.post(
        f"/api/reviews/{case_id}/approve", json={"reviewer": "op-demo"}
    )
    assert approved.status_code == 200

    field_edit = client.put(f"/api/emergency/{case_id}/fields", json={"age_years": 50})
    assert field_edit.status_code == 409
    assert field_edit.json()["error"]["code"] == "conflict"

    transcript_edit = client.post(
        f"/api/emergency/{case_id}/transcript",
        json={"transcript_edited": "Synthetic edited transcript."},
    )
    assert transcript_edit.status_code == 409

    recompute = client.post("/api/recommendations", json={"case_id": case_id})
    assert recompute.status_code == 409


def test_review_validation_and_missing_recommendation_errors(
    client: TestClient, backend: TestBackend
) -> None:
    missing = client.post(
        "/api/reviews/missing-case/approve", json={"reviewer": "op-demo"}
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"

    case_id = _create_pending_case(client)
    blank_reviewer = client.post(
        f"/api/reviews/{case_id}/approve", json={"reviewer": "   "}
    )
    assert blank_reviewer.status_code == 422
    assert blank_reviewer.json()["error"]["code"] == "validation_error"

    extra_field = client.post(
        f"/api/reviews/{case_id}/approve",
        json={"reviewer": "op-demo", "unexpected": True},
    )
    assert extra_field.status_code == 422

    now = utc_now()
    backend.cases.create(
        CaseRecord(
            case_id="case-no-recommendation",
            input_type=InputType.TEXT,
            status=CaseStatus.PENDING_REVIEW,
            created_at=now,
            updated_at=now,
        )
    )
    no_recommendation = client.post(
        "/api/reviews/case-no-recommendation/approve",
        json={"reviewer": "op-demo"},
    )
    assert no_recommendation.status_code == 409
    assert no_recommendation.json()["error"]["code"] == "conflict"

    backend.cases.create(
        CaseRecord(
            case_id="case-received",
            input_type=InputType.TEXT,
            status=CaseStatus.RECEIVED,
            created_at=now,
            updated_at=now,
        )
    )
    not_pending = client.post(
        "/api/reviews/case-received/approve", json={"reviewer": "op-demo"}
    )
    assert not_pending.status_code == 409
    assert not_pending.json()["error"]["code"] == "conflict"
