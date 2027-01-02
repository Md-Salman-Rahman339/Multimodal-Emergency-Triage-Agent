"""HTTPX API client and typed error model for the Streamlit frontend.

The client talks only to the configured FastAPI backend. It maps every backend
error envelope into a safe :class:`APIError` that pages can render without
leaking raw response bodies, stack traces, or secrets.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
from urllib.parse import quote

import httpx

from app.config import FrontendConfig, load_frontend_config, normalize_api_base_url
from app.utils.constants import AUDIO_CONTENT_TYPE_BY_EXTENSION

NETWORK_ERROR_CODE = "network_error"
TIMEOUT_ERROR_CODE = "timeout"
INVALID_RESPONSE_CODE = "invalid_response"
_MAX_ERROR_MESSAGE_LENGTH = 500


class APIError(Exception):
    """Typed, display-safe error raised for failed backend API calls."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, str]] | None = None,
        correlation_id: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = list(details or [])
        self.correlation_id = correlation_id or None
        super().__init__(self.__str__())

    @property
    def is_unreachable(self) -> bool:
        """Whether the request failed before a backend HTTP response arrived."""
        return self.status_code == 0 and self.code in {
            NETWORK_ERROR_CODE,
            TIMEOUT_ERROR_CODE,
        }

    @property
    def is_conflict(self) -> bool:
        """Whether the backend rejected the operation due to state conflict."""
        return self.status_code == 409

    @property
    def is_validation_error(self) -> bool:
        """Whether the backend reported request validation details."""
        return self.status_code == 422

    def __str__(self) -> str:
        prefix = f"{self.status_code} {self.code}" if self.status_code else self.code
        return f"{prefix}: {self.message}"


def _safe_text(value: Any, fallback: str) -> str:
    if isinstance(value, str):
        cleaned = value.strip()
        if cleaned:
            return cleaned[:_MAX_ERROR_MESSAGE_LENGTH]
    return fallback


def _parse_error_details(raw_details: Any) -> list[dict[str, str]]:
    if not isinstance(raw_details, list):
        return []
    parsed: list[dict[str, str]] = []
    for item in raw_details:
        if not isinstance(item, dict):
            continue
        field = _safe_text(item.get("field"), "request")
        reason = _safe_text(item.get("reason"), "invalid value")
        parsed.append({"field": field, "reason": reason})
    return parsed


def _fallback_message(status_code: int) -> str:
    fallback_by_status = {
        404: "Resource not found.",
        409: "Operation conflicts with the current case state.",
        413: "Uploaded payload is too large.",
        415: "Unsupported audio file type.",
        422: "Request validation failed.",
        503: "Backend service is unavailable.",
    }
    if status_code in fallback_by_status:
        return fallback_by_status[status_code]
    if 300 <= status_code < 400:
        return "Backend returned an unexpected redirect."
    if status_code >= 500:
        return "Backend encountered an internal error."
    return f"Backend request failed with status {status_code}."


def parse_error_response(response: httpx.Response) -> APIError:
    """Convert an unsuccessful HTTP response into a safe :class:`APIError`."""
    header_correlation_id = response.headers.get("X-Correlation-ID", "").strip()
    try:
        payload = response.json()
    except ValueError:
        payload = None

    code = f"http_{response.status_code}"
    message = _fallback_message(response.status_code)
    details: list[dict[str, str]] = []
    correlation_id = header_correlation_id or None

    if isinstance(payload, dict):
        error_block = payload.get("error")
        if isinstance(error_block, dict):
            code = _safe_text(error_block.get("code"), code)
            message = _safe_text(error_block.get("message"), message)
            details = _parse_error_details(error_block.get("details"))
            correlation_id = (
                _safe_text(error_block.get("correlation_id"), "") or correlation_id
            )
    return APIError(
        status_code=response.status_code,
        code=code,
        message=message,
        details=details,
        correlation_id=correlation_id,
    )


def parse_json_object(response: httpx.Response) -> dict[str, Any]:
    """Parse a successful response body as a JSON object."""
    header_correlation_id = response.headers.get("X-Correlation-ID", "").strip()
    try:
        payload = response.json()
    except ValueError as exc:
        raise APIError(
            status_code=response.status_code,
            code=INVALID_RESPONSE_CODE,
            message="Backend returned an unreadable response.",
            correlation_id=header_correlation_id or None,
        ) from exc
    if not isinstance(payload, dict):
        raise APIError(
            status_code=response.status_code,
            code=INVALID_RESPONSE_CODE,
            message="Backend returned an unexpected response shape.",
            correlation_id=header_correlation_id or None,
        )
    return payload


@runtime_checkable
class TriageAPI(Protocol):
    """Backend API operations consumed by the Streamlit pages."""

    def post_text(self, text: str, operator_id: str | None = None) -> dict[str, Any]:
        """Submit Bangla/Banglish emergency text."""
        ...

    def post_audio(
        self,
        file_bytes: bytes,
        filename: str,
        operator_id: str | None = None,
        language: str = "bn",
    ) -> dict[str, Any]:
        """Submit an audio upload for transcription and triage processing."""
        ...

    def get_case(self, case_id: str) -> dict[str, Any]:
        """Fetch full stored case detail."""
        ...

    def update_transcript(
        self,
        case_id: str,
        transcript_edited: str,
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        """Persist an operator transcript correction."""
        ...

    def update_fields(
        self,
        case_id: str,
        updates: dict[str, Any],
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        """Persist partial operator patient-field corrections."""
        ...

    def list_ambulances(self, status: str | None = None) -> dict[str, Any]:
        """List simulated ambulances with an optional status filter."""
        ...

    def list_hospitals(self) -> dict[str, Any]:
        """List simulated hospitals and facility availability."""
        ...

    def post_recommendation(self, case_id: str) -> dict[str, Any]:
        """Request recommendation recomputation for an existing case."""
        ...

    def approve(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Approve a pending-review case through the review endpoint."""
        ...

    def reject(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Reject a pending-review case through the review endpoint."""
        ...

    def audit_logs(
        self,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        """Query ordered audit events."""
        ...

    def evaluation_summary(self) -> dict[str, Any]:
        """Return measured evaluation artifacts or the not-measured state."""
        ...

    def health(self) -> dict[str, Any]:
        """Return non-sensitive backend health status."""
        ...


class HttpxTriageAPI:
    """HTTPX implementation of :class:`TriageAPI` for the FastAPI backend."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        config: FrontendConfig | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        resolved = config or load_frontend_config()
        if base_url is not None:
            resolved = replace(
                resolved,
                api_base_url=normalize_api_base_url(base_url),
            )
        self._config = resolved
        self._owns_client = client is None
        self._client = client or httpx.Client(
            base_url=resolved.api_base_url,
            timeout=httpx.Timeout(
                resolved.read_timeout_seconds,
                connect=resolved.connect_timeout_seconds,
            ),
            headers={"Accept": "application/json"},
            follow_redirects=False,
        )

    @property
    def config(self) -> FrontendConfig:
        """Return the validated configuration used by this client."""
        return self._config

    def close(self) -> None:
        """Close the underlying HTTPX client when owned by this instance."""
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> HttpxTriageAPI:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any | None = None,
        data: dict[str, str] | None = None,
        files: dict[str, tuple[str, bytes, str]] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            response = self._client.request(
                method,
                path,
                json=json_body,
                data=data,
                files=files,
                params=params,
                headers={"Accept": "application/json"},
            )
        except httpx.TimeoutException as exc:
            raise APIError(
                status_code=0,
                code=TIMEOUT_ERROR_CODE,
                message=("Backend request timed out. Check the API service and retry."),
            ) from exc
        except httpx.RequestError as exc:
            raise APIError(
                status_code=0,
                code=NETWORK_ERROR_CODE,
                message=(
                    "Could not reach the backend API. "
                    "Check that the API is running and retry."
                ),
            ) from exc
        if not response.is_success:
            raise parse_error_response(response)
        return parse_json_object(response)

    def post_text(
        self,
        text: str,
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        """Submit emergency text and let the backend validate and process it."""
        payload: dict[str, Any] = {"text": text}
        if operator_id is not None:
            payload["operator_id"] = operator_id
        return self._request("POST", "api/emergency/text", json_body=payload)

    def post_audio(
        self,
        file_bytes: bytes,
        filename: str,
        operator_id: str | None = None,
        language: str = "bn",
    ) -> dict[str, Any]:
        """Submit an audio upload as multipart form data."""
        safe_name = Path(filename or "upload.bin").name or "upload.bin"
        suffix = Path(safe_name).suffix.lower()
        content_type = AUDIO_CONTENT_TYPE_BY_EXTENSION.get(
            suffix, "application/octet-stream"
        )
        form_data: dict[str, str] = {"language": language or "bn"}
        if operator_id is not None:
            form_data["operator_id"] = operator_id
        files = {"file": (safe_name, file_bytes, content_type)}
        return self._request(
            "POST",
            "api/emergency/audio",
            data=form_data,
            files=files,
        )

    def get_case(self, case_id: str) -> dict[str, Any]:
        """Fetch the stored case detail payload."""
        encoded = quote(case_id, safe="")
        return self._request("GET", f"api/emergency/{encoded}")

    def update_transcript(
        self,
        case_id: str,
        transcript_edited: str,
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        """Persist an edited transcript and trigger backend re-extraction."""
        payload: dict[str, Any] = {"transcript_edited": transcript_edited}
        if operator_id is not None:
            payload["operator_id"] = operator_id
        encoded = quote(case_id, safe="")
        return self._request(
            "POST",
            f"api/emergency/{encoded}/transcript",
            json_body=payload,
        )

    def update_fields(
        self,
        case_id: str,
        updates: dict[str, Any],
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        """Persist partial operator corrections for patient fields."""
        payload = dict(updates)
        if operator_id is not None:
            payload["operator_id"] = operator_id
        encoded = quote(case_id, safe="")
        return self._request(
            "PUT",
            f"api/emergency/{encoded}/fields",
            json_body=payload,
        )

    def list_ambulances(self, status: str | None = None) -> dict[str, Any]:
        """List simulated ambulances, optionally filtered by validated status."""
        params: dict[str, Any] | None = None
        if status is not None:
            params = {"status": status}
        return self._request("GET", "api/ambulances", params=params)

    def list_hospitals(self) -> dict[str, Any]:
        """List simulated hospitals with nested facility availability."""
        return self._request("GET", "api/hospitals")

    def post_recommendation(self, case_id: str) -> dict[str, Any]:
        """Request recomputation of the recommendation for an existing case."""
        return self._request(
            "POST",
            "api/recommendations",
            json_body={"case_id": case_id},
        )

    def _review_action(
        self,
        case_id: str,
        action: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"reviewer": reviewer}
        if notes is not None:
            payload["notes"] = notes
        encoded = quote(case_id, safe="")
        return self._request(
            "POST",
            f"api/reviews/{encoded}/{action}",
            json_body=payload,
        )

    def approve(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Record an explicit human approval via the review endpoint."""
        return self._review_action(case_id, "approve", reviewer, notes)

    def reject(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Record an explicit human rejection via the review endpoint."""
        return self._review_action(case_id, "reject", reviewer, notes)

    def audit_logs(
        self,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        """Query ordered audit events with optional case/type filters."""
        params: dict[str, Any] = {"limit": limit}
        if case_id is not None:
            params["case_id"] = case_id
        if event_type is not None:
            params["event_type"] = event_type
        return self._request("GET", "api/audit-logs", params=params)

    def evaluation_summary(self) -> dict[str, Any]:
        """Fetch measured evaluation artifacts or the not-measured state."""
        return self._request("GET", "api/evaluation/summary")

    def health(self) -> dict[str, Any]:
        """Fetch non-sensitive backend health information."""
        return self._request("GET", "api/health")


def build_client_from_env(
    env: Mapping[str, str] | None = None,
) -> HttpxTriageAPI:
    """Create a client using validated environment configuration."""
    return HttpxTriageAPI(config=load_frontend_config(env))


__all__ = [
    "APIError",
    "HttpxTriageAPI",
    "INVALID_RESPONSE_CODE",
    "NETWORK_ERROR_CODE",
    "TIMEOUT_ERROR_CODE",
    "TriageAPI",
    "build_client_from_env",
    "parse_error_response",
    "parse_json_object",
]
