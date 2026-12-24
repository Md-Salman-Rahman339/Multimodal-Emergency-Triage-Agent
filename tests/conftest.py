"""Shared pytest fixtures for offline backend tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fakes import TestBackend, build_backend


@pytest.fixture
def backend(tmp_path: Path) -> TestBackend:
    """Build a temporary SQLite backend with a fake orchestrator."""
    return build_backend(tmp_path)


@pytest.fixture
def client(backend: TestBackend) -> Iterator[TestClient]:
    """Yield a TestClient with application lifespan entered."""
    with TestClient(backend.app) as test_client:
        yield test_client
