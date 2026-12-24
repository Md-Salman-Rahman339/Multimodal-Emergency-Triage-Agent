"""Security and contract-safety tests for the implemented HTTP API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from fakes import TestBackend

EXPECTED_ROUTES = {
    "/api/emergency/text": {"post"},
    "/api/emergency/audio": {"post"},
    "/api/emergency/{case_id}": {"get"},
    "/api/emergency/{case_id}/transcript": {"post"},
    "/api/emergency/{case_id}/fields": {"put"},
    "/api/ambulances": {"get"},
    "/api/hospitals": {"get"},
    "/api/recommendations": {"post"},
    "/api/reviews/{case_id}/approve": {"post"},
    "/api/reviews/{case_id}/reject": {"post"},
    "/api/audit-logs": {"get"},
    "/api/evaluation/summary": {"get"},
    "/api/health": {"get"},
}


def test_openapi_lists_all_documented_routes(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    for path, methods in EXPECTED_ROUTES.items():
        assert path in paths, path
        for method in methods:
            assert method in paths[path], (path, method)


def test_validation_errors_do_not_echo_input_or_stack_traces(
    client: TestClient,
) -> None:
    marker = "secret-marker-value-not-to-echo"
    response = client.post(
        "/api/emergency/text",
        json={"text": "Synthetic text", "operator_id": [marker]},
    )

    assert response.status_code == 422
    assert marker not in response.text
    assert "Traceback" not in response.text
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"]
    assert body["error"]["correlation_id"]


def test_audio_upload_ignores_client_path_traversal_filename(
    client: TestClient, backend: TestBackend
) -> None:
    response = client.post(
        "/api/emergency/audio",
        files={
            "file": (
                "../../evil.wav",
                b"RIFF-synthetic-audio",
                "audio/wav",
            )
        },
    )

    assert response.status_code == 201, response.text
    case_id = str(response.json()["case_id"])
    stored = backend.cases.get(case_id)
    assert stored is not None
    assert stored.audio_ref is not None
    assert ".." not in stored.audio_ref
    assert stored.audio_ref.endswith(".wav")
    assert list(backend.audio_dir.glob("*")) == []


def test_correlation_id_is_preserved_or_generated(
    client: TestClient,
) -> None:
    supplied = client.get(
        "/api/health", headers={"X-Correlation-ID": "corr-security-1"}
    )
    assert supplied.status_code == 200
    assert supplied.headers["X-Correlation-ID"] == "corr-security-1"

    generated = client.post("/api/emergency/text", json={"text": "   "})
    assert generated.status_code == 422
    correlation_id = generated.headers["X-Correlation-ID"]
    assert correlation_id
    assert generated.json()["error"]["correlation_id"] == correlation_id
