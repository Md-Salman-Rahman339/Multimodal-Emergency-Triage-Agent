"""Tests for backend runtime settings added for full integration."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from triage.config.settings import Settings


def test_runtime_settings_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.data_dir == Path("./data")
    assert settings.embedding_backend == "hash"
    assert settings.protocol_include_drafts is True
    assert settings.auto_seed_data is True
    assert settings.graph_dir == Path("./data/graph")
    assert settings.protocols_dir == Path("./data/protocols")
    assert settings.scenarios_dir == Path("./data/scenarios")


def test_runtime_settings_normalize_and_parse_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATA_DIR", "./custom-data")
    monkeypatch.setenv("EMBEDDING_BACKEND", " E5 ")
    monkeypatch.setenv("PROTOCOL_INCLUDE_DRAFTS", "false")
    monkeypatch.setenv("AUTO_SEED_DATA", "false")
    settings = Settings(_env_file=None)
    assert settings.data_dir == Path("./custom-data")
    assert settings.embedding_backend == "e5"
    assert settings.protocol_include_drafts is False
    assert settings.auto_seed_data is False


def test_runtime_settings_reject_invalid_values(tmp_path: Path) -> None:
    file_path = tmp_path / "not-a-dir.txt"
    file_path.write_text("x", encoding="utf-8")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_dir=file_path)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, data_dir=Path("."))
    with pytest.raises(ValidationError):
        Settings(_env_file=None, embedding_backend="unknown")  # type: ignore[arg-type]
