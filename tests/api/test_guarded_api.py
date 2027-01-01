"""Tests for default guarded review and audit behaviour in the API app."""

from __future__ import annotations

from fastapi.testclient import TestClient

from fakes import TestBackend
from triage.core.models import AuditEvent


def test_default_api_rejects_automated_reviewer_identity(
    client: TestClient,
) -> None:
    submitted = client.post(
        "/api/emergency/text",
        json={"text": "Synthetic emergency text for guarded review."},
    )
    assert submitted.status_code == 201, submitted.text
    case_id = str(submitted.json()["case_id"])

    for reviewer in ("agent", "system", "bot", "agent:auto"):
        rejected = client.post(
            f"/api/reviews/{case_id}/approve",
            json={"reviewer": reviewer},
        )
        assert rejected.status_code == 409, rejected.text
        assert rejected.json()["error"]["code"] == "conflict"

    detail = client.get(f"/api/emergency/{case_id}").json()
    assert detail["case"]["status"] == "pending_review"
    assert detail["review"] is None

    approved = client.post(
        f"/api/reviews/{case_id}/approve",
        json={"reviewer": "op-human", "notes": "Verified synthetic draft."},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"


def test_default_api_redacts_sensitive_audit_payload_values(
    client: TestClient,
    backend: TestBackend,
) -> None:
    marker = "sk-secret99999999"
    submitted = client.post(
        "/api/emergency/text",
        json={
            "text": f"Synthetic caller text containing {marker}",
            "operator_id": "op-1",
        },
    )
    assert submitted.status_code == 201, submitted.text
    case_id = str(submitted.json()["case_id"])

    guarded_audit = backend.app.state.audit
    guarded_audit.append(
        AuditEvent(
            case_id=case_id,
            event_type="error",
            actor="system",
            payload={
                "raw_text": f"Synthetic caller text containing {marker}",
                "api_key": marker,
            },
        )
    )
    stored_events = backend.audit.list_for_case(case_id)
    assert stored_events
    serialized = str([event.payload for event in stored_events])
    assert marker not in serialized
    assert "Synthetic caller text containing" not in serialized
    assert any(event.payload.get("api_key") == "[REDACTED]" for event in stored_events)

    detail = client.get(f"/api/emergency/{case_id}").json()
    assert detail["audit_events"]
    assert marker not in str([event["payload"] for event in detail["audit_events"]])
