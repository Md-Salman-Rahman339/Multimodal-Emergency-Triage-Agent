"""HTTPX API client tests using an offline mock transport."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
from app.config import FrontendConfig
from app.utils.clients import HttpxTriageAPI, build_client_from_env

RequestHandler = Callable[[httpx.Request], httpx.Response]


def _build_api(
    handler: RequestHandler,
) -> tuple[HttpxTriageAPI, list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def capture(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return handler(request)

    transport = httpx.MockTransport(capture)
    http_client = httpx.Client(
        base_url="http://testserver",
        transport=transport,
    )
    api = HttpxTriageAPI(
        config=FrontendConfig(api_base_url="http://testserver"),
        client=http_client,
    )
    return api, requests


def _json_handler(payload: dict[str, Any]) -> RequestHandler:
    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json=payload, headers={"X-Correlation-ID": "cid-1"})

    return handler


def test_post_text_maps_request_payload_and_parses_response() -> None:
    api, requests = _build_api(_json_handler({"case_id": "case-1", "status": "ok"}))
    result = api.post_text("Emergency text", operator_id="op-1")
    assert result == {"case_id": "case-1", "status": "ok"}
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert request.url.path == "/api/emergency/text"
    assert request.headers["accept"] == "application/json"
    assert _json_body(request) == {
        "text": "Emergency text",
        "operator_id": "op-1",
    }


def test_post_text_omits_missing_operator() -> None:
    api, requests = _build_api(_json_handler({"case_id": "case-1"}))
    api.post_text("Emergency text")
    assert _json_body(requests[0]) == {"text": "Emergency text"}


def test_post_audio_builds_multipart_upload_with_allowlisted_type() -> None:
    api, requests = _build_api(_json_handler({"case_id": "case-2"}))
    result = api.post_audio(
        b"RIFFfake",
        "clips/sample.wav",
        operator_id="op-1",
        language="bn",
    )
    assert result == {"case_id": "case-2"}
    request = requests[0]
    assert request.method == "POST"
    assert request.url.path == "/api/emergency/audio"
    content_type = request.headers["content-type"]
    assert content_type.startswith("multipart/form-data")
    body = request.content
    assert b'filename="sample.wav"' in body
    assert b"audio/wav" in body
    assert b'name="language"' in body
    assert b'name="operator_id"' in body
    assert b"op-1" in body


def test_post_audio_uses_generic_type_for_unsupported_extension() -> None:
    api, requests = _build_api(_json_handler({"case_id": "case-3"}))
    api.post_audio(b"data", "payload.exe")
    body = requests[0].content
    assert b'filename="payload.exe"' in body
    assert b"application/octet-stream" in body
    assert b'name="operator_id"' not in body


def test_get_case_url_encodes_case_id() -> None:
    api, requests = _build_api(_json_handler({"case": {"case_id": "case/1"}}))
    api.get_case("case/1")
    request = requests[0]
    assert request.method == "GET"
    assert request.url.raw_path == b"/api/emergency/case%2F1"


def test_update_transcript_maps_payload() -> None:
    api, requests = _build_api(_json_handler({"case_id": "case-1"}))
    api.update_transcript("case-1", "Edited transcript", operator_id="op-2")
    request = requests[0]
    assert request.method == "POST"
    assert request.url.path == "/api/emergency/case-1/transcript"
    assert _json_body(request) == {
        "transcript_edited": "Edited transcript",
        "operator_id": "op-2",
    }


def test_update_fields_maps_partial_payload() -> None:
    api, requests = _build_api(_json_handler({"case_id": "case-1"}))
    api.update_fields(
        "case-1",
        {"age_years": None, "breathing": "difficult"},
        operator_id="op-1",
    )
    request = requests[0]
    assert request.method == "PUT"
    assert request.url.path == "/api/emergency/case-1/fields"
    assert _json_body(request) == {
        "age_years": None,
        "breathing": "difficult",
        "operator_id": "op-1",
    }


def test_resource_and_recommendation_methods_map_paths_and_params() -> None:
    api, requests = _build_api(_json_handler({"ok": True}))
    api.list_ambulances()
    api.list_ambulances(status="available")
    api.list_hospitals()
    api.post_recommendation("case-9")
    assert requests[0].method == "GET"
    assert requests[0].url.path == "/api/ambulances"
    assert "status" not in requests[0].url.params
    assert requests[1].url.params["status"] == "available"
    assert requests[2].url.path == "/api/hospitals"
    assert requests[3].method == "POST"
    assert requests[3].url.path == "/api/recommendations"
    assert _json_body(requests[3]) == {"case_id": "case-9"}


def test_review_methods_map_paths_and_optional_notes() -> None:
    api, requests = _build_api(_json_handler({"status": "approved"}))
    api.approve("case-1", "reviewer-1", "Looks consistent")
    api.reject("case-1", "reviewer-1")
    assert requests[0].method == "POST"
    assert requests[0].url.path == "/api/reviews/case-1/approve"
    assert _json_body(requests[0]) == {
        "reviewer": "reviewer-1",
        "notes": "Looks consistent",
    }
    assert requests[1].url.path == "/api/reviews/case-1/reject"
    assert _json_body(requests[1]) == {"reviewer": "reviewer-1"}


def test_audit_evaluation_and_health_methods_map_paths() -> None:
    api, requests = _build_api(_json_handler({"events": []}))
    api.audit_logs(case_id="case-1", event_type="fields_updated", limit=25)
    api.audit_logs()
    api.evaluation_summary()
    api.health()
    assert requests[0].url.path == "/api/audit-logs"
    assert requests[0].url.params["case_id"] == "case-1"
    assert requests[0].url.params["event_type"] == "fields_updated"
    assert requests[0].url.params["limit"] == "25"
    assert requests[1].url.params["limit"] == "100"
    assert "case_id" not in requests[1].url.params
    assert requests[2].url.path == "/api/evaluation/summary"
    assert requests[3].url.path == "/api/health"


def test_build_client_from_env_uses_validated_configuration() -> None:
    api = build_client_from_env(
        {
            "API_BASE_URL": "https://triage.example.test/base/",
            "MAX_UPLOAD_MB": "12",
        }
    )
    try:
        assert api.config.api_base_url == "https://triage.example.test/base"
        assert api.config.max_upload_mb == 12
    finally:
        api.close()


def test_context_manager_closes_owned_client() -> None:
    with build_client_from_env({"API_BASE_URL": "http://127.0.0.1:8000"}) as api:
        assert isinstance(api, HttpxTriageAPI)
        internal_client = api._client
    assert internal_client.is_closed


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content.decode("utf-8"))
