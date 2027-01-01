"""Tests for frontend runtime configuration parsing."""

from __future__ import annotations

import pytest
from app.config import (
    DEFAULT_API_BASE_URL,
    DEFAULT_MAX_UPLOAD_MB,
    FrontendConfig,
    FrontendConfigError,
    load_frontend_config,
    normalize_api_base_url,
    parse_max_upload_mb,
)


def test_load_config_defaults_when_env_empty() -> None:
    config = load_frontend_config({})
    assert config == FrontendConfig(
        api_base_url=DEFAULT_API_BASE_URL,
        connect_timeout_seconds=5.0,
        read_timeout_seconds=30.0,
        max_upload_mb=DEFAULT_MAX_UPLOAD_MB,
    )


def test_normalize_base_url_strips_trailing_slash_and_normalizes_scheme() -> None:
    assert normalize_api_base_url("HTTPS://Example.org:8443/") == (
        "https://Example.org:8443"
    )
    assert normalize_api_base_url("http://127.0.0.1:8000/prefix/") == (
        "http://127.0.0.1:8000/prefix"
    )


def test_empty_base_url_uses_local_default() -> None:
    assert normalize_api_base_url("   ") == DEFAULT_API_BASE_URL
    assert normalize_api_base_url(None) == DEFAULT_API_BASE_URL


@pytest.mark.parametrize(
    "raw_url",
    [
        "ftp://example.org",
        "example.org:8000",
        "http://",
        "https://user:secret@example.org",
        "http://example.org/?token=abc",
        "http://example.org/#fragment",
        "http://example.org:99999",
        "http://example.org/with space",
        "http://example.org/\x00",
    ],
)
def test_normalize_base_url_rejects_unsafe_values(raw_url: str) -> None:
    with pytest.raises(FrontendConfigError):
        normalize_api_base_url(raw_url)


def test_parse_max_upload_mb_uses_default_for_missing_value() -> None:
    assert parse_max_upload_mb(None) == DEFAULT_MAX_UPLOAD_MB
    assert parse_max_upload_mb("  ") == DEFAULT_MAX_UPLOAD_MB


@pytest.mark.parametrize(("raw", "expected"), [("1", 1), ("25", 25), ("100", 100)])
def test_parse_max_upload_mb_accepts_documented_range(raw: str, expected: int) -> None:
    assert parse_max_upload_mb(raw) == expected


@pytest.mark.parametrize("raw", ["zero", "0", "-5", "101", "2.5"])
def test_parse_max_upload_mb_rejects_invalid_values(raw: str) -> None:
    with pytest.raises(FrontendConfigError):
        parse_max_upload_mb(raw)


def test_load_config_combines_validated_values() -> None:
    config = load_frontend_config(
        {
            "API_BASE_URL": "https://triage.example.test/api-root/",
            "MAX_UPLOAD_MB": "10",
        }
    )
    assert config.api_base_url == "https://triage.example.test/api-root"
    assert config.max_upload_mb == 10


def test_load_config_surfaces_invalid_environment_values() -> None:
    with pytest.raises(FrontendConfigError):
        load_frontend_config(
            {"API_BASE_URL": "https://example.test", "MAX_UPLOAD_MB": "500"}
        )
