"""Tests for validated application settings and secret handling."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from triage.config.settings import Settings

_ENV_KEYS = (
    "DB_PATH",
    "LOG_LEVEL",
    "WHISPER_MODEL_SIZE",
    "EMBEDDING_MODEL",
    "LLM_PROVIDER",
    "LLM_API_KEY",
    "LLM_MODEL",
    "TOP_K",
    "MAX_UPLOAD_MB",
    "MAX_AUDIO_SECONDS",
    "API_BASE_URL",
    "ESCALATION_CONFIDENCE_THRESHOLD",
    "ALLOW_LLM_EXPLANATION",
    "API_KEY",
)


@pytest.fixture(autouse=True)
def _clear_settings_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
        monkeypatch.delenv(key.lower(), raising=False)


def _write_env(path: Path, values: dict[str, str]) -> Path:
    lines = [f"{key}={value}" for key, value in values.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_defaults_match_documented_development_values() -> None:
    settings = Settings(_env_file=None)

    assert settings.db_path == Path("./data/triage.sqlite3")
    assert settings.log_level == "INFO"
    assert settings.whisper_model_size == "small"
    assert settings.embedding_model == "intfloat/multilingual-e5-base"
    assert settings.llm_provider == "provider-neutral"
    assert settings.llm_api_key is None
    assert settings.llm_model == "replace-me"
    assert settings.top_k == 4
    assert settings.max_upload_mb == 25
    assert settings.max_audio_seconds == 120
    assert settings.api_base_url == "http://127.0.0.1:8000"
    assert settings.escalation_confidence_threshold == 0.7
    assert settings.allow_llm_explanation is False
    assert settings.api_key is None


def test_settings_load_from_dotenv_file(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        {
            "DB_PATH": "./data/from-dotenv.sqlite3",
            "LOG_LEVEL": "debug",
            "WHISPER_MODEL_SIZE": "base",
            "EMBEDDING_MODEL": "intfloat/multilingual-e5-small",
            "LLM_PROVIDER": "Provider-Neutral",
            "LLM_API_KEY": "super-secret-local-key",
            "LLM_MODEL": "synthetic-model",
            "TOP_K": "6",
            "MAX_UPLOAD_MB": "10",
            "MAX_AUDIO_SECONDS": "60",
            "API_BASE_URL": "http://127.0.0.1:9000/",
            "ESCALATION_CONFIDENCE_THRESHOLD": "0.65",
            "ALLOW_LLM_EXPLANATION": "true",
            "API_KEY": "local-api-secret",
        },
    )

    settings = Settings(_env_file=env_file)

    assert settings.db_path == Path("./data/from-dotenv.sqlite3")
    assert settings.log_level == "DEBUG"
    assert settings.whisper_model_size == "base"
    assert settings.embedding_model == "intfloat/multilingual-e5-small"
    assert settings.llm_provider == "provider-neutral"
    assert isinstance(settings.llm_api_key, SecretStr)
    assert settings.llm_api_key.get_secret_value() == "super-secret-local-key"
    assert settings.llm_model == "synthetic-model"
    assert settings.top_k == 6
    assert settings.max_upload_mb == 10
    assert settings.max_audio_seconds == 60
    assert settings.api_base_url == "http://127.0.0.1:9000"
    assert settings.escalation_confidence_threshold == 0.65
    assert settings.allow_llm_explanation is True
    assert isinstance(settings.api_key, SecretStr)
    assert settings.api_key.get_secret_value() == "local-api-secret"


def test_environment_variables_override_dotenv_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        {
            "TOP_K": "6",
            "LLM_API_KEY": "file-secret",
            "LOG_LEVEL": "DEBUG",
        },
    )
    monkeypatch.setenv("TOP_K", "9")
    monkeypatch.setenv("LLM_API_KEY", "environment-secret")

    settings = Settings(_env_file=env_file)

    assert settings.top_k == 9
    assert settings.log_level == "DEBUG"
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "environment-secret"


def test_secrets_are_masked_in_representations_and_serialized_output() -> None:
    settings = Settings(
        _env_file=None,
        llm_api_key="super-secret-local-key",
        api_key="local-api-secret",
    )

    secret = "super-secret-local-key"
    backend_secret = "local-api-secret"
    rendered = [
        repr(settings),
        str(settings),
        settings.model_dump_json(),
        str(settings.model_dump()),
    ]
    for output in rendered:
        assert secret not in output
        assert backend_secret not in output

    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == secret
    assert settings.api_key is not None
    assert settings.api_key.get_secret_value() == backend_secret


def test_validation_errors_do_not_leak_secret_values(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        {
            "LLM_API_KEY": "super-secret-local-key",
            "API_KEY": "local-api-secret",
            "TOP_K": "0",
        },
    )

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=env_file)

    message = str(exc_info.value)
    assert "super-secret-local-key" not in message
    assert "local-api-secret" not in message


def test_blank_secret_values_become_none(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        {
            "LLM_API_KEY": "",
            "API_KEY": "   ",
        },
    )

    settings = Settings(_env_file=env_file)

    assert settings.llm_api_key is None
    assert settings.api_key is None


def test_values_are_normalized() -> None:
    settings = Settings(
        _env_file=None,
        log_level="debug",
        whisper_model_size="  SMALL  ",
        embedding_model="  intfloat/multilingual-e5-base  ",
        llm_provider="  Provider-Neutral  ",
        llm_model="  synthetic-model  ",
        api_base_url=" https://example.test/api/ ",
    )

    assert settings.log_level == "DEBUG"
    assert settings.whisper_model_size == "small"
    assert settings.embedding_model == "intfloat/multilingual-e5-base"
    assert settings.llm_provider == "provider-neutral"
    assert settings.llm_model == "synthetic-model"
    assert settings.api_base_url == "https://example.test/api"


@pytest.mark.parametrize("log_level", ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
def test_all_log_levels_are_accepted(log_level: str) -> None:
    assert Settings(_env_file=None, log_level=log_level).log_level == log_level


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("log_level", "VERBOSE"),
        ("whisper_model_size", ""),
        ("whisper_model_size", "   "),
        ("whisper_model_size", "small model"),
        ("whisper_model_size", "../small"),
        ("embedding_model", "   "),
        ("llm_provider", " "),
        ("llm_model", ""),
        ("top_k", "0"),
        ("top_k", "21"),
        ("top_k", "not-an-int"),
        ("max_upload_mb", "0"),
        ("max_upload_mb", "101"),
        ("max_audio_seconds", "0"),
        ("max_audio_seconds", "601"),
        ("escalation_confidence_threshold", "-0.01"),
        ("escalation_confidence_threshold", "1.01"),
        ("allow_llm_explanation", "maybe"),
        ("api_base_url", "not-a-url"),
        ("api_base_url", "ftp://example.test"),
        ("api_base_url", "http://"),
        ("api_base_url", "http://example.test/api path"),
        ("db_path", ""),
        ("db_path", "."),
    ],
)
def test_invalid_settings_are_rejected(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field: value})


def test_database_path_must_not_be_a_directory(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="directory"):
        Settings(_env_file=None, db_path=tmp_path)


def test_boundary_values_are_accepted(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        db_path=tmp_path / "nested" / "triage.sqlite3",
        top_k=1,
        max_upload_mb=1,
        max_audio_seconds=1,
        escalation_confidence_threshold=0.0,
    )
    upper = Settings(
        _env_file=None,
        top_k=20,
        max_upload_mb=100,
        max_audio_seconds=600,
        escalation_confidence_threshold=1.0,
        allow_llm_explanation=True,
    )

    assert settings.db_path == tmp_path / "nested" / "triage.sqlite3"
    assert settings.escalation_confidence_threshold == 0.0
    assert upper.top_k == 20
    assert upper.max_upload_mb == 100
    assert upper.max_audio_seconds == 600
    assert upper.escalation_confidence_threshold == 1.0
    assert upper.allow_llm_explanation is True


def test_unrelated_environment_variables_are_ignored(tmp_path: Path) -> None:
    env_file = _write_env(
        tmp_path / ".env",
        {"UNRELATED_SETTING": "ignored-value", "LOG_LEVEL": "WARNING"},
    )

    settings = Settings(_env_file=env_file)

    assert settings.log_level == "WARNING"


def test_repository_env_example_loads_without_real_secrets() -> None:
    env_example = Path(__file__).resolve().parents[2] / ".env.example"

    settings = Settings(_env_file=env_example)

    assert settings.llm_provider == "provider-neutral"
    assert settings.llm_model == "replace-me"
    assert settings.llm_api_key is not None
    assert settings.llm_api_key.get_secret_value() == "replace-me"
    assert settings.allow_llm_explanation is False
    assert "llm_api_key=SecretStr('**********')" in repr(settings)
    assert "api_key=SecretStr('**********')" in repr(settings)
