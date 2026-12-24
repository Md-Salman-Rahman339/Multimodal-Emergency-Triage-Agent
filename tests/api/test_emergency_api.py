"""API tests for emergency intake, case detail, transcript and field routes."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from fakes import TestBackend, build_backend
from triage.core.exceptions import ServiceUnavailableError

SAMPLE_TEXT = "Synthetic Bangla emergency description for API testing."
EXPECTED_TEXT_EVENTS = [
    "case_received",
    "fields_extracted",
    "protocols_retrieved",
    "resources_filtered",
    "route_computed",
    "safety_validated",
    "recommendation_created",
]


def _submit_text(
    client: TestClient,
    text: str = SAMPLE_TEXT,
    *,
    headers: dict[str, str] | None = None,
) -> dict[str, object]:
    response = client.post(
        "/api/emergency/text",
        json={"text": text, "operator_id": "op-demo"},
        headers=headers or {},
    )
    assert response.status_code == 201, response.text
    payload: dict[str, object] = response.json()
    return payload


def test_submit_text_returns_pending_review_with_ordered_audit(
    client: TestClient, backend: TestBackend
) -> None:
    response = client.post(
        "/api/emergency/text",
        json={"text": SAMPLE_TEXT, "operator_id": "op-demo"},
        headers={"X-Correlation-ID": "corr-text-001"},
    )

    assert response.status_code == 201
    assert response.headers["X-Correlation-ID"] == "corr-text-001"
    body = response.json()
    assert body["case_id"]
    assert body["status"] == "pending_review"
    assert body["input_type"] == "text"
    assert body["patient_fields"]["age_years"] == 45
    assert body["missing_fields"] == []
    assert body["flags"] == ["requires_review"]
    assert body["requires_human_review"] is True
    assert "Academic simulation only" in body["disclaimer"]
    assert [event["event_type"] for event in body["audit_events"]] == (
        EXPECTED_TEXT_EVENTS
    )
    assert [event["seq"] for event in body["audit_events"]] == list(
        range(1, len(EXPECTED_TEXT_EVENTS) + 1)
    )

    stored_case = backend.cases.get(str(body["case_id"]))
    assert stored_case is not None
    assert stored_case.status.value == "pending_review"
    recommendation = backend.recommendations.get_latest_for_case(str(body["case_id"]))
    assert recommendation is not None
    assert recommendation.status.value == "pending_review"


def test_submit_text_validation_errors_use_error_envelope(
    client: TestClient,
) -> None:
    cases: list[tuple[dict[str, object], str]] = [
        ({"text": "   "}, "text"),
        ({"text": "x" * 2001}, "text"),
        ({"text": "Synthetic text\x00with control"}, "text"),
        ({"text": SAMPLE_TEXT, "unexpected": True}, "unexpected"),
    ]
    for payload, field_name in cases:
        response = client.post("/api/emergency/text", json=payload)
        assert response.status_code == 422, response.text
        body = response.json()
        assert body["error"]["code"] == "validation_error"
        assert body["error"]["correlation_id"]
        assert response.headers["X-Correlation-ID"] == body["error"]["correlation_id"]
        assert any(field_name in detail["field"] for detail in body["error"]["details"])
        assert "Traceback" not in response.text


def test_unknown_case_and_unknown_route_return_error_envelopes(
    client: TestClient,
) -> None:
    missing_case = client.get("/api/emergency/missing-case")
    assert missing_case.status_code == 404
    assert missing_case.json()["error"]["code"] == "not_found"
    assert missing_case.json()["error"]["correlation_id"]

    missing_route = client.get("/api/does-not-exist")
    assert missing_route.status_code == 404
    assert missing_route.json()["error"]["code"] == "not_found"

    wrong_method = client.post("/api/health")
    assert wrong_method.status_code == 405
    assert wrong_method.json()["error"]["code"] == "validation_error"


def test_audio_submit_succeeds_and_cleans_temporary_file(
    client: TestClient, backend: TestBackend
) -> None:
    response = client.post(
        "/api/emergency/audio",
        files={"file": ("synthetic-clip.wav", b"RIFF-synthetic-audio", "audio/wav")},
        data={"operator_id": "op-demo", "language": "bn"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "pending_review"
    assert body["input_type"] == "audio"
    assert body["transcript"] == "Synthetic fake ASR transcript."
    assert body["asr_metadata"]["model_name"] == "fake-asr"
    event_types = [event["event_type"] for event in body["audit_events"]]
    assert event_types[:2] == ["case_received", "asr_completed"]
    assert event_types[-1] == "recommendation_created"

    stored = backend.cases.get(str(body["case_id"]))
    assert stored is not None
    assert stored.audio_ref is not None
    assert stored.audio_ref.endswith(".wav")
    assert "synthetic-clip" not in stored.audio_ref
    assert list(backend.audio_dir.glob("*")) == []


def test_audio_validation_rejects_invalid_uploads(
    client: TestClient,
) -> None:
    unsupported = client.post(
        "/api/emergency/audio",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert unsupported.status_code == 415
    assert unsupported.json()["error"]["code"] == "unsupported_media_type"

    empty = client.post(
        "/api/emergency/audio",
        files={"file": ("empty.wav", b"", "audio/wav")},
    )
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "validation_error"

    oversized = client.post(
        "/api/emergency/audio",
        files={
            "file": (
                "large.wav",
                b"x" * (2 * 1024 * 1024 + 1),
                "audio/wav",
            )
        },
    )
    assert oversized.status_code == 413
    assert oversized.json()["error"]["code"] == "too_large"

    missing_file = client.post("/api/emergency/audio", data={"language": "bn"})
    assert missing_file.status_code == 422
    assert missing_file.json()["error"]["code"] == "validation_error"


def test_get_case_detail_returns_full_case_state(
    client: TestClient,
) -> None:
    created = _submit_text(client)
    case_id = str(created["case_id"])

    response = client.get(f"/api/emergency/{case_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["case"]["case_id"] == case_id
    assert body["case"]["status"] == "pending_review"
    assert body["case"]["raw_text"] == SAMPLE_TEXT
    assert body["recommendation"]["status"] == "pending_review"
    assert body["sources"] == []
    assert body["hospital_entries"] == []
    assert body["routes"] == []
    assert body["review"] is None
    assert body["flags"] == ["requires_review"]
    assert body["missing_fields"] == []
    assert body["requires_human_review"] is True
    assert [event["event_type"] for event in body["audit_events"]] == (
        EXPECTED_TEXT_EVENTS
    )


def test_transcript_edit_persists_audits_and_recomputes(
    client: TestClient, backend: TestBackend
) -> None:
    audio = client.post(
        "/api/emergency/audio",
        files={"file": ("clip.wav", b"RIFF-synthetic-audio", "audio/wav")},
    )
    case_id = str(audio.json()["case_id"])

    response = client.post(
        f"/api/emergency/{case_id}/transcript",
        json={
            "transcript_edited": "Operator corrected synthetic transcript.",
            "operator_id": "op-demo",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["transcript_edited"] == "Operator corrected synthetic transcript."
    assert body["status"] == "pending_review"
    event_types = [event["event_type"] for event in body["audit_events"]]
    assert event_types.count("transcript_edited") == 1
    assert event_types.count("recommendation_created") == 2
    assert event_types[-2:] == [
        "transcript_edited",
        "recommendation_created",
    ]
    recommendations = backend.recommendations.list_for_case(case_id)
    assert len(recommendations) == 2
    assert "recomputed" in recommendations[0].summary.lower()

    assert (
        client.post(
            f"/api/emergency/{case_id}/transcript",
            json={"transcript_edited": "   "},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/emergency/missing/transcript",
            json={"transcript_edited": "Synthetic text."},
        ).status_code
        == 404
    )


def test_field_update_merges_existing_values_and_recomputes(
    client: TestClient, backend: TestBackend
) -> None:
    created = _submit_text(client)
    case_id = str(created["case_id"])

    response = client.put(
        f"/api/emergency/{case_id}/fields",
        json={
            "age_years": 50,
            "consciousness": "unknown",
            "operator_id": "op-demo",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["patient_fields"]["age_years"] == 50
    assert body["patient_fields"]["consciousness"] == "unknown"
    assert body["patient_fields"]["breathing"] == "difficult"
    assert body["patient_fields"]["reported_symptoms"] == ["chest_pain"]
    assert body["patient_fields"]["extraction_method"] == "operator"
    assert body["missing_fields"] == ["consciousness"]
    event_types = [event["event_type"] for event in body["audit_events"]]
    assert event_types.count("fields_updated") == 1
    assert event_types[-2:] == ["fields_updated", "recommendation_created"]
    assert backend.recommendations.get_latest_for_case(case_id) is not None

    assert (
        client.put(
            f"/api/emergency/{case_id}/fields",
            json={"age_years": 121},
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/emergency/{case_id}/fields",
            json={"operator_id": "op-demo"},
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/emergency/{case_id}/fields",
            json={"consciousness": None},
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/emergency/missing/fields",
            json={"age_years": 40},
        ).status_code
        == 404
    )
    unknown_node = client.put(
        f"/api/emergency/{case_id}/fields",
        json={"location_node_id": "missing-node"},
    )
    assert unknown_node.status_code == 422
    assert unknown_node.json()["error"]["code"] == "validation_error"


def test_recommendation_recompute_endpoint_and_errors(
    client: TestClient,
) -> None:
    created = _submit_text(client)
    case_id = str(created["case_id"])

    response = client.post("/api/recommendations", json={"case_id": case_id})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "pending_review"
    assert body["case_id"] == case_id
    assert [event["event_type"] for event in body["audit_events"]][-1] == (
        "recommendation_created"
    )
    assert (
        client.post(
            "/api/recommendations", json={"case_id": "missing-case"}
        ).status_code
        == 404
    )


def test_orchestrator_failure_marks_failed_and_returns_safe_503(
    tmp_path: Path,
) -> None:
    backend = build_backend(
        tmp_path,
        process_error=ServiceUnavailableError("fake dependency unavailable"),
    )
    with TestClient(backend.app) as client:
        response = client.post("/api/emergency/text", json={"text": SAMPLE_TEXT})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
    assert response.json()["error"]["message"] == "fake dependency unavailable"
    cases = backend.cases.list_recent(limit=1)
    assert len(cases) == 1
    assert cases[0].status.value == "failed"
    events = backend.audit.list_for_case(cases[0].case_id)
    assert events[-1].event_type == "error"
    assert events[-1].payload["stage"] == "orchestrator"


def test_unexpected_failure_returns_safe_500_envelope(tmp_path: Path) -> None:
    secret_detail = "super-secret-detail-should-not-leak"
    backend = build_backend(tmp_path, process_error=RuntimeError(secret_detail))
    with TestClient(backend.app, raise_server_exceptions=False) as client:
        response = client.post("/api/emergency/text", json={"text": SAMPLE_TEXT})

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert response.json()["error"]["message"] == (
        "An unexpected internal error occurred."
    )
    assert secret_detail not in response.text
    assert "Traceback" not in response.text
    assert backend.cases.list_recent(limit=1)[0].status.value == "failed"
