"""Validated application settings loaded from environment and `.env` files."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, TypeAlias
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel: TypeAlias = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    """Runtime configuration for the backend and service adapters.

    Environment variables use the uppercase field names (for example ``DB_PATH``
    and ``LLM_API_KEY``). Local values may also be placed in a `.env` file that is
    never committed. Secret fields use ``SecretStr`` so they are masked in string
    representations, logs and serialized summaries.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    db_path: Path = Path("./data/triage.sqlite3")
    data_dir: Path = Path("./data")
    log_level: LogLevel = "INFO"
    whisper_model_size: str = "small"
    embedding_model: str = "intfloat/multilingual-e5-base"
    embedding_backend: Literal["hash", "e5"] = "hash"
    protocol_include_drafts: bool = True
    auto_seed_data: bool = True
    llm_provider: str = "provider-neutral"
    llm_api_key: SecretStr | None = None
    llm_model: str = "replace-me"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)
    llm_max_retries: int = Field(default=2, ge=0, le=5)
    top_k: int = Field(default=4, ge=1, le=20)
    max_upload_mb: int = Field(default=25, ge=1, le=100)
    max_audio_seconds: int = Field(default=120, ge=1, le=600)
    api_base_url: str = "http://127.0.0.1:8000"
    escalation_confidence_threshold: float = Field(default=0.7, ge=0.0, le=1.0)
    allow_llm_explanation: bool = False
    api_key: SecretStr | None = None

    @field_validator("db_path")
    @classmethod
    def _validate_db_path(cls, value: Path) -> Path:
        raw = str(value).strip()
        if raw in {"", "."}:
            raise ValueError("db_path must be a non-empty file path")
        if "\x00" in raw:
            raise ValueError("db_path must not contain null bytes")
        if value.exists() and value.is_dir():
            raise ValueError("db_path must be a file path, not a directory")
        return value

    @field_validator("data_dir")
    @classmethod
    def _validate_data_dir(cls, value: Path) -> Path:
        raw = str(value).strip()
        if raw in {"", "."}:
            raise ValueError("data_dir must be a non-empty directory path")
        if "\x00" in raw:
            raise ValueError("data_dir must not contain null bytes")
        if value.exists() and not value.is_dir():
            raise ValueError("data_dir must be a directory path, not a file")
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("embedding_backend", mode="before")
    @classmethod
    def _normalize_embedding_backend(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("whisper_model_size", mode="before")
    @classmethod
    def _normalize_whisper_model_size(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("whisper_model_size must not be empty")
        if not all(character.isalnum() or character in "-_." for character in cleaned):
            raise ValueError("whisper_model_size contains unsupported characters")
        return cleaned

    @field_validator("embedding_model", "llm_model")
    @classmethod
    def _validate_non_empty_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("value must not be empty")
        return cleaned

    @field_validator("llm_provider")
    @classmethod
    def _validate_llm_provider(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not cleaned:
            raise ValueError("llm_provider must not be empty")
        return cleaned

    @field_validator("llm_api_key", "api_key", mode="before")
    @classmethod
    def _blank_secret_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("api_base_url", "llm_base_url")
    @classmethod
    def _validate_api_base_url(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if any(character.isspace() for character in cleaned):
            raise ValueError("base URL must not contain whitespace")
        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base URL must be an http(s) URL with a host")
        return cleaned

    @property
    def graph_dir(self) -> Path:
        """Directory containing synthetic graph and resource CSV fixtures."""
        return self.data_dir / "graph"

    @property
    def protocols_dir(self) -> Path:
        """Directory containing synthetic protocol Markdown and provenance."""
        return self.data_dir / "protocols"

    @property
    def scenarios_dir(self) -> Path:
        """Directory containing synthetic scenario splits."""
        return self.data_dir / "scenarios"


__all__ = ["LogLevel", "Settings"]
