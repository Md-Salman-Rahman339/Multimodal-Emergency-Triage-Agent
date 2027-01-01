"""Tests for the offline system evaluation runner and artifact contract."""

from __future__ import annotations

import json
from pathlib import Path

from triage.api.deps import FileEvaluationSummaryProvider
from triage.config.settings import Settings
from triage.evaluation.system_runner import run_system_evaluation

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def test_system_evaluation_writes_measured_artifact_without_fabrication(
    tmp_path: Path,
) -> None:
    settings = Settings(
        _env_file=None,
        db_path=tmp_path / "unused.sqlite3",
        data_dir=DATA_DIR,
        embedding_backend="hash",
        protocol_include_drafts=True,
        auto_seed_data=True,
    )
    output_root = tmp_path / "experiments"
    payload = run_system_evaluation(
        settings,
        split="dev",
        run_id="test-run",
        output_root=output_root,
        latency_sample_size=3,
    )
    assert payload["status"] == "measured"
    assert payload["run_id"] == "test-run"
    assert payload["run_date"]
    assert payload["sample_size"] > 0
    config = payload["config"]
    assert config["split"] == "dev"
    assert config["extractor"] == "RegexExtractor"
    assert config["embedding_backend"] == "hash"
    metrics = payload["metrics"]
    assert set(metrics) >= {
        "extraction",
        "retrieval",
        "routing",
        "latency",
        "safety",
    }
    assert "wer" not in metrics
    extraction = metrics["extraction"]
    assert 0.0 <= extraction["exact_match_accuracy"] <= 1.0
    assert 0.0 <= extraction["symptom_micro_f1"] <= 1.0
    assert 0.0 <= extraction["fabricated_value_rate"] <= 1.0
    retrieval = metrics["retrieval"]
    assert 0.0 <= retrieval["precision_at_3"] <= 1.0
    assert 0.0 <= retrieval["recall_at_3"] <= 1.0
    assert 0.0 <= retrieval["mrr"] <= 1.0
    routing = metrics["routing"]
    assert routing["pairs_evaluated"] > 0
    assert routing["cost_equal_rate"] == 1.0
    assert routing["astar_explored_mean"] > 0.0
    assert metrics["latency"]["end_to_end_p50_ms"] >= 0.0
    assert metrics["latency"]["end_to_end_p95_ms"] >= 0.0
    assert metrics["safety"]["safety_failures"] == 0
    assert metrics["safety"]["cases_evaluated"] == 3

    artifact_path = output_root / "test-run" / "metrics.json"
    assert artifact_path.is_file()
    loaded = json.loads(artifact_path.read_text(encoding="utf-8"))
    assert loaded == payload
    summary = FileEvaluationSummaryProvider(output_root).get_summary()
    assert summary["status"] == "measured"
    assert summary["run_id"] == "test-run"
    assert (
        summary["metrics"]["extraction"]["exact_match_accuracy"]
        == (extraction["exact_match_accuracy"])
    )
