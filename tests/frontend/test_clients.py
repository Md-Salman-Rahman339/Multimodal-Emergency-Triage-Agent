"""HTTPX API client tests using an offline mock transport."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from app.config import FrontendConfig
from app.utils.clients import (
    APIError,
    HttpxTriageAPI,
    build_client_from_env,
)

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


def _error_handler(
    status_code: int,
    payload: Any,
    *,
    correlation_header: str | None = None,
) -> RequestHandler:
    def handler(request: httpx.Request) -> httpx.Response:
        del request
        headers: dict[str, str] = {}
        if correlation_header is not None:
            headers["X-Correlation-ID"] = correlation_header
        if isinstance(payload, (dict, list)):
            return httpx.Response(status_code, json=payload, headers=headers)
        return httpx.Response(
            status_code,
            content=str(payload).encode("utf-8"),
            headers=headers,
        )

    return handler


def test_error_envelope_is_parsed_into_typed_api_error() -> None:
    api, _ = _build_api(
        _error_handler(
            404,
            {
                "error": {
                    "code": "not_found",
                    "message": "Case 'missing' not found",
                    "details": [
                        {"field": "case_id", "reason": "does not exist"},
                        "ignored",
                    ],
                    "correlation_id": "body-cid",
                }
            },
            correlation_header="header-cid",
        )
    )
    with pytest.raises(APIError) as exc_info:
        api.get_case("missing")
    error = exc_info.value
    assert error.status_code == 404
    assert error.code == "not_found"
    assert error.message == "Case 'missing' not found"
    assert error.details == [
        {"field": "case_id", "reason": "does not exist"},
    ]
    assert error.correlation_id == "body-cid"
    assert error.is_conflict is False
    assert error.is_validation_error is False
    assert error.is_unreachable is False
    assert str(error) == "404 not_found: Case 'missing' not found"


def test_error_header_correlation_id_is_fallback() -> None:
    api, _ = _build_api(
        _error_handler(
            422,
            {
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed.",
                    "details": [],
                    "correlation_id": "",
                }
            },
            correlation_header="header-only",
        )
    )
    with pytest.raises(APIError) as exc_info:
        api.post_text("bad")
    error = exc_info.value
    assert error.is_validation_error is True
    assert error.correlation_id == "header-only"


@pytest.mark.parametrize(
    ("status_code", "expected_code", "expected_message"),
    [
        (404, "http_404", "Resource not found."),
        (409, "http_409", "Operation conflicts with the current case state."),
        (413, "http_413", "Uploaded payload is too large."),
        (415, "http_415", "Unsupported audio file type."),
        (422, "http_422", "Request validation failed."),
        (503, "http_503", "Backend service is unavailable."),
        (500, "http_500", "Backend encountered an internal error."),
        (302, "http_302", "Backend returned an unexpected redirect."),
    ],
)
def test_non_json_errors_use_safe_status_fallback(
    status_code: int,
    expected_code: str,
    expected_message: str,
) -> None:
    api, _ = _build_api(_error_handler(status_code, "raw backend trace"))
    with pytest.raises(APIError) as exc_info:
        api.health()
    error = exc_info.value
    assert error.code == expected_code
    assert error.message == expected_message
    assert "raw backend trace" not in error.message


def test_unreadable_success_response_raises_invalid_response_error() -> None:
    api, _ = _build_api(
        lambda request: httpx.Response(
            200,
            content=b"not-json",
            headers={"X-Correlation-ID": "cid-json"},
        )
    )
    with pytest.raises(APIError) as exc_info:
        api.health()
    error = exc_info.value
    assert error.status_code == 200
    assert error.code == "invalid_response"
    assert error.message == "Backend returned an unreadable response."
    assert error.correlation_id == "cid-json"


def test_non_object_success_response_raises_invalid_response_error() -> None:
    api, _ = _build_api(_json_handler(["not", "an", "object"]))
    with pytest.raises(APIError) as exc_info:
        api.health()
    error = exc_info.value
    assert error.code == "invalid_response"
    assert error.message == "Backend returned an unexpected response shape."


def test_timeout_is_mapped_to_safe_unreachable_error() -> None:
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("secret upstream detail", request=request)

    api, _ = _build_api(timeout_handler)
    with pytest.raises(APIError) as exc_info:
        api.health()
    error = exc_info.value
    assert error.status_code == 0
    assert error.code == "timeout"
    assert error.is_unreachable is True
    assert "secret upstream detail" not in error.message


def test_connection_failure_is_mapped_to_safe_unreachable_error() -> None:
    def connect_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused to internal host", request=request)

    api, _ = _build_api(connect_handler)
    with pytest.raises(APIError) as exc_info:
        api.list_ambulances()
    error = exc_info.value
    assert error.status_code == 0
    assert error.code == "network_error"
    assert error.is_unreachable is True
    assert "connection refused to internal host" not in error.message


def test_audio_upload_error_envelope_is_surfaced() -> None:
    api, _ = _build_api(
        _error_handler(
            415,
            {
                "error": {
                    "code": "unsupported_media_type",
                    "message": "Only WAV, MP3, M4A or OGG audio uploads are supported",
                    "details": [],
                    "correlation_id": "cid-audio",
                }
            },
        )
    )
    with pytest.raises(APIError) as exc_info:
        api.post_audio(b"data", "clip.txt")
    error = exc_info.value
    assert error.status_code == 415
    assert error.code == "unsupported_media_type"
    assert error.correlation_id == "cid-audio"
    assert "WAV" in error.message


def _json_body(request: httpx.Request) -> Any:
    return json.loads(request.content.decode("utf-8"))
