"""Validated runtime configuration for the Streamlit frontend.

Only non-secret settings are exposed to the UI: the backend API base URL and the
documented upload limit. Secret values stay on the backend and are never read or
stored by the frontend.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

DEFAULT_API_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_CONNECT_TIMEOUT_SECONDS = 5.0
DEFAULT_READ_TIMEOUT_SECONDS = 30.0
DEFAULT_MAX_UPLOAD_MB = 25
MIN_UPLOAD_MB = 1
MAX_UPLOAD_MB = 100
_ALLOWED_SCHEMES = frozenset({"http", "https"})


class FrontendConfigError(ValueError):
    """Raised when frontend environment configuration is invalid."""


@dataclass(frozen=True)
class FrontendConfig:
    """Non-secret settings used by the dashboard client and pages."""

    api_base_url: str = DEFAULT_API_BASE_URL
    connect_timeout_seconds: float = DEFAULT_CONNECT_TIMEOUT_SECONDS
    read_timeout_seconds: float = DEFAULT_READ_TIMEOUT_SECONDS
    max_upload_mb: int = DEFAULT_MAX_UPLOAD_MB


def normalize_api_base_url(raw_value: str | None) -> str:
    """Validate and normalize the configured API base URL.

    Empty or missing values fall back to the local development default. Only
    plain ``http``/``https`` URLs with a host are accepted; credentials, query
    strings and fragments are rejected so the URL cannot smuggle secrets or
    unexpected query parameters into every request.
    """
    candidate = (raw_value or "").strip()
    if not candidate:
        return DEFAULT_API_BASE_URL
    if any(ord(character) < 32 or ord(character) == 127 for character in candidate):
        raise FrontendConfigError("API_BASE_URL must not contain control characters")
    if any(character.isspace() for character in candidate):
        raise FrontendConfigError("API_BASE_URL must not contain whitespace")
    parsed = urlsplit(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise FrontendConfigError("API_BASE_URL must use http or https")
    if not parsed.hostname:
        raise FrontendConfigError("API_BASE_URL must include a hostname")
    if parsed.username is not None or parsed.password is not None:
        raise FrontendConfigError("API_BASE_URL must not include credentials")
    if parsed.query or parsed.fragment:
        raise FrontendConfigError("API_BASE_URL must not include query or fragment")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise FrontendConfigError("API_BASE_URL has an invalid port") from exc
    path = parsed.path.rstrip("/")
    normalized = urlunsplit((scheme, parsed.netloc, path, "", ""))
    return normalized or DEFAULT_API_BASE_URL


def parse_max_upload_mb(raw_value: str | None) -> int:
    """Parse and validate the documented ``MAX_UPLOAD_MB`` limit."""
    candidate = (raw_value or "").strip()
    if not candidate:
        return DEFAULT_MAX_UPLOAD_MB
    try:
        parsed = int(candidate)
    except ValueError as exc:
        raise FrontendConfigError("MAX_UPLOAD_MB must be an integer") from exc
    if not MIN_UPLOAD_MB <= parsed <= MAX_UPLOAD_MB:
        raise FrontendConfigError(
            f"MAX_UPLOAD_MB must be between {MIN_UPLOAD_MB} and {MAX_UPLOAD_MB}"
        )
    return parsed


def load_frontend_config(
    env: Mapping[str, str] | None = None,
) -> FrontendConfig:
    """Build a :class:`FrontendConfig` from environment values."""
    source = os.environ if env is None else env
    api_base_url = normalize_api_base_url(source.get("API_BASE_URL"))
    max_upload_mb = parse_max_upload_mb(source.get("MAX_UPLOAD_MB"))
    return FrontendConfig(
        api_base_url=api_base_url,
        max_upload_mb=max_upload_mb,
    )


__all__ = [
    "DEFAULT_API_BASE_URL",
    "DEFAULT_CONNECT_TIMEOUT_SECONDS",
    "DEFAULT_MAX_UPLOAD_MB",
    "DEFAULT_READ_TIMEOUT_SECONDS",
    "FrontendConfig",
    "FrontendConfigError",
    "MAX_UPLOAD_MB",
    "MIN_UPLOAD_MB",
    "load_frontend_config",
    "normalize_api_base_url",
    "parse_max_upload_mb",
]
