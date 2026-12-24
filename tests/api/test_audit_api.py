"""API tests for audit log query endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

TEXT = "Synthetic emergency description for audit API tests."


def _create_case(client: TestClient, text: str = TEXT) -> str:
    response = client.post("/api/emergency/text", json={"text": text})
    assert response.status_code == 201, response.text
    return str(response.json()["case_id"])


def test_audit_logs_filter_order_and_limit(client: TestClient) -> None:
    first_case = _create_case(client)
    second_case = _create_case(client, "Synthetic second emergency case.")

    case_response = client.get("/api/audit-logs", params={"case_id": first_case})
    assert case_response.status_code == 200
    events = case_response.json()["events"]
    assert [event["seq"] for event in events] == list(range(1, 8))
    assert all(event["case_id"] == first_case for event in events)
    assert events[0]["event_type"] == "case_received"

    received_only = client.get(
        "/api/audit-logs",
        params={"event_type": "case_received"},
    )
    assert received_only.status_code == 200
    received_events = received_only.json()["events"]
    assert len(received_events) == 2
    assert all(event["event_type"] == "case_received" for event in received_events)
    assert {event["case_id"] for event in received_events} == {
        first_case,
        second_case,
    }

    limited = client.get("/api/audit-logs", params={"limit": 2})
    assert limited.status_code == 200
    assert len(limited.json()["events"]) == 2

    unknown = client.get("/api/audit-logs", params={"case_id": "missing-case"})
    assert unknown.status_code == 200
    assert unknown.json()["events"] == []


def test_audit_logs_include_review_event_in_sequence(client: TestClient) -> None:
    case_id = _create_case(client)
    approved = client.post(
        f"/api/reviews/{case_id}/approve", json={"reviewer": "op-demo"}
    )
    assert approved.status_code == 200

    response = client.get("/api/audit-logs", params={"case_id": case_id})

    assert response.status_code == 200
    events = response.json()["events"]
    assert len(events) == 8
    assert [event["seq"] for event in events] == list(range(1, 9))
    assert events[-1]["event_type"] == "review_approved"


def test_audit_logs_validation_errors_use_envelope(client: TestClient) -> None:
    for params in (
        {"limit": 0},
        {"limit": 501},
        {"limit": "not-an-int"},
        {"case_id": ""},
    ):
        response = client.get("/api/audit-logs", params=params)
        assert response.status_code == 422, response.text
        body = response.json()
        assert body["error"]["code"] == "validation_error"
        assert body["error"]["details"]
        assert body["error"]["correlation_id"]
