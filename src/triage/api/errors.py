"""Consistent HTTP error envelopes, exception handlers and correlation helpers."""

from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from triage.core.exceptions import TriageError

logger = logging.getLogger("triage.api.errors")

_STATUS_BY_CODE: dict[str, int] = {
    "validation_error": 422,
    "not_found": 404,
    "conflict": 409,
    "too_large": 413,
    "unsupported_media_type": 415,
    "service_unavailable": 503,
    "internal_error": 500,
}


def _correlation_id(request: Request) -> str:
    value = getattr(request.state, "correlation_id", None)
    if isinstance(value, str) and value:
        return value
    return str(uuid4())


def _error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
    correlation_id: str | None = None,
) -> JSONResponse:
    payload: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
            "correlation_id": correlation_id or "",
        }
    }
    headers = {"X-Correlation-ID": correlation_id} if correlation_id else None
    return JSONResponse(
        content=payload,
        status_code=status_code,
        headers=headers,
    )


async def _triage_error_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, TriageError):
        return _error_response(
            status_code=500,
            code="internal_error",
            message="An unexpected internal error occurred.",
            correlation_id=_correlation_id(request),
        )
    status_code = _STATUS_BY_CODE.get(exc.code, 500)
    return _error_response(
        status_code=status_code,
        code=exc.code,
        message=exc.message,
        details=exc.details,
        correlation_id=_correlation_id(request),
    )


async def _request_validation_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        return _error_response(
            status_code=422,
            code="validation_error",
            message="Request validation failed.",
            correlation_id=_correlation_id(request),
        )
    details: list[dict[str, str]] = []
    for error in exc.errors():
        raw_location = error.get("loc", ())
        location_parts = [
            str(part)
            for part in raw_location
            if part not in {"body", "query", "path", "header", "cookie"}
        ]
        field_name = ".".join(location_parts) or "request"
        details.append(
            {
                "field": field_name,
                "reason": str(error.get("msg", "invalid value")),
            }
        )
    return _error_response(
        status_code=422,
        code="validation_error",
        message="Request validation failed.",
        details=details,
        correlation_id=_correlation_id(request),
    )


async def _http_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    status_code = 500
    detail = "An unexpected internal error occurred."
    if isinstance(exc, StarletteHTTPException):
        status_code = exc.status_code
        detail = exc.detail if isinstance(exc.detail, str) else ""
    if status_code == 404:
        code = "not_found"
        message = "Resource not found."
    elif status_code == 405:
        code = "validation_error"
        message = "Method not allowed."
    elif status_code == 413:
        code = "too_large"
        message = "Uploaded payload is too large."
    elif status_code == 415:
        code = "unsupported_media_type"
        message = "Unsupported media type."
    elif status_code == 409:
        code = "conflict"
        message = detail or "Operation conflicts with the current state."
    elif status_code >= 500:
        code = "internal_error"
        message = "An unexpected internal error occurred."
    else:
        code = "validation_error"
        message = detail or "Request validation failed."
    return _error_response(
        status_code=status_code,
        code=code,
        message=message,
        correlation_id=_correlation_id(request),
    )


async def _unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    correlation_id = _correlation_id(request)
    logger.exception("Unhandled API error (correlation_id=%s)", correlation_id)
    return _error_response(
        status_code=500,
        code="internal_error",
        message="An unexpected internal error occurred.",
        correlation_id=correlation_id,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the common error envelope handlers to the application."""
    app.add_exception_handler(TriageError, _triage_error_handler)
    app.add_exception_handler(RequestValidationError, _request_validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unhandled_exception_handler)


__all__ = ["register_exception_handlers"]
