"""Tests for serving measured system evaluation artifacts through the API."""

from __future__ import annotations

from pathlib import Path

from app.utils.evaluation_views import build_evaluation_overview
from fastapi.testclient import TestClient

from triage.bootstrap import build_default_application
from triage.config.settings import Settings
from triage.evaluation.system_runner import run_system_evaluation

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def test_default_app_serves_measured_evaluation_artifact_for_frontend(
    tmp_path: Path,
) -> None:
    settings = Settings(
        _env_file=None,
        db_path=tmp_path / "eval_api.sqlite3",
        data_dir=DATA_DIR,
        embedding_backend="hash",
        protocol_include_drafts=True,
        auto_seed_data=True,
    )
    output_root = tmp_path / "experiments"
    artifact = run_system_evaluation(
        settings,
        split="dev",
        run_id="integration-run",
        output_root=output_root,
        latency_sample_size=2,
    )
    app = build_default_application(settings, experiments_dir=output_root)
    with TestClient(app) as client:
        response = client.get("/api/evaluation/summary")
        assert response.status_code == 200, response.text
        summary = response.json()
    assert summary["status"] == "measured"
    assert summary["run_id"] == "integration-run"
    assert summary["run_date"] == artifact["run_date"]
    assert summary["sample_size"] == artifact["sample_size"]
    assert summary["metrics"]["extraction"] == artifact["metrics"]["extraction"]
    assert summary["metrics"]["routing"]["cost_equal_rate"] == 1.0

    overview = build_evaluation_overview(summary)
    assert overview["not_measured"] is False
    assert overview["has_any_metrics"] is True
    group_keys = {group["key"] for group in overview["groups"] if group["rows"]}
    assert {"extraction", "retrieval", "routing", "latency", "safety"} <= group_keys
    by_key = {group["key"]: group for group in overview["groups"]}
    assert by_key["extraction"]["rows"]
    assert by_key["wer"]["rows"] == []
    assert all(row["value"] != "Unknown" for row in by_key["routing"]["rows"])
