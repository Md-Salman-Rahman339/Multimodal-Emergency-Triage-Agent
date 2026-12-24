"""API tests for health and evaluation summary endpoints."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from fakes import build_backend
from triage.api.deps import FileEvaluationSummaryProvider


def test_health_endpoint_returns_safe_status(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "db": "ok",
        "index_loaded": True,
    }


def test_evaluation_summary_empty_state_when_no_artifacts(
    client: TestClient,
) -> None:
    response = client.get("/api/evaluation/summary")

    assert response.status_code == 200
    assert response.json() == {
        "status": "not_measured",
        "metrics": None,
        "message": "No evaluation run has been recorded.",
    }


def test_evaluation_summary_returns_measured_artifact_without_paths(
    tmp_path: Path,
) -> None:
    experiments = tmp_path / "experiments"
    run_dir = experiments / "run-001"
    run_dir.mkdir(parents=True)
    (run_dir / "metrics.json").write_text(
        json.dumps(
            {
                "status": "measured",
                "metrics": {"wer": 0.12},
                "config": {
                    "model": "synthetic-model",
                    "file_path": "/private/raw/artifact/path",
                },
                "run_date": "2026-12-24",
            }
        ),
        encoding="utf-8",
    )
    backend = build_backend(
        tmp_path,
        evaluation_provider=FileEvaluationSummaryProvider(experiments),
    )

    with TestClient(backend.app) as client:
        response = client.get("/api/evaluation/summary")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "measured"
    assert body["metrics"] == {"wer": 0.12}
    assert body["config"] == {"model": "synthetic-model"}
    assert body["run_date"] == "2026-12-24"
    assert "/private/raw/artifact/path" not in response.text


def test_evaluation_summary_invalid_artifact_returns_503(
    tmp_path: Path,
) -> None:
    experiments = tmp_path / "experiments"
    run_dir = experiments / "run-001"
    run_dir.mkdir(parents=True)
    (run_dir / "metrics.json").write_text("{not valid json", encoding="utf-8")
    backend = build_backend(
        tmp_path,
        evaluation_provider=FileEvaluationSummaryProvider(experiments),
    )

    with TestClient(backend.app) as client:
        response = client.get("/api/evaluation/summary")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
