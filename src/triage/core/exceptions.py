"""Domain exceptions mapped to the backend error envelope.

Exceptions carry a stable machine-readable ``code``, a safe message and optional
structured details. HTTP status mapping and response envelopes are transport
concerns handled in ``triage.api.errors``; these classes stay framework-free.
"""

from __future__ import annotations

from typing import Any, ClassVar

ErrorDetail = dict[str, str]


class TriageError(Exception):
    """Base class for expected domain and service errors."""

    code: ClassVar[str] = "internal_error"
    default_message: ClassVar[str] = "An unexpected internal error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        details: list[ErrorDetail] | None = None,
    ) -> None:
        """Create an error with a safe, non-empty message and optional details."""
        cleaned = message.strip() if message is not None else ""
        self.message = cleaned or self.default_message
        self.details: list[ErrorDetail] = [dict(item) for item in details or []]
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-ready representation without transport metadata."""
        return {
            "code": self.code,
            "message": self.message,
            "details": [dict(item) for item in self.details],
        }


class TriageValidationError(TriageError):
    """Invalid request, contract or domain value."""

    code = "validation_error"
    default_message = "Request validation failed."


class NotFoundError(TriageError):
    """Requested resource does not exist."""

    code = "not_found"
    default_message = "Resource not found."


class ConflictError(TriageError):
    """Operation conflicts with the current resource state."""

    code = "conflict"
    default_message = "Operation conflicts with the current state."


class PayloadTooLargeError(TriageError):
    """Uploaded payload exceeds the configured limit."""

    code = "too_large"
    default_message = "Uploaded payload is too large."


class UnsupportedMediaTypeError(TriageError):
    """Uploaded media type is not supported."""

    code = "unsupported_media_type"
    default_message = "Unsupported media type."


class ServiceUnavailableError(TriageError):
    """A required dependency is unavailable or failed safely."""

    code = "service_unavailable"
    default_message = "A required service is unavailable."


class InternalError(TriageError):
    """Unexpected internal failure with a safe public message."""

    code = "internal_error"
    default_message = "An unexpected internal error occurred."


__all__ = [
    "ConflictError",
    "ErrorDetail",
    "InternalError",
    "NotFoundError",
    "PayloadTooLargeError",
    "ServiceUnavailableError",
    "TriageError",
    "TriageValidationError",
    "UnsupportedMediaTypeError",
]
