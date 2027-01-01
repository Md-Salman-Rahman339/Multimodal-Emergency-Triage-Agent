"""Reproducible offline system evaluation runner.

Runs the real synthetic runtime on development fixtures (no external models or
network) and writes ``experiments/<run_id>/metrics.json`` in the open metrics
shape consumed by ``GET /api/evaluation/summary``. Every value is computed from
synthetic data; any unrun group (e.g. ASR WER while audio is deferred) is simply
omitted so the dashboard shows "Not yet measured" for it.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from triage.agent.schemas import ComparisonRouteOutput
from triage.bootstrap import build_runtime
from triage.config.settings import Settings
from triage.core.enums import CaseStatus, InputType
from triage.core.models import CaseRecord, PatientFields
from triage.evaluation.agent_metrics import compute_latency_percentiles
from triage.evaluation.extraction_metrics import extraction_report
from triage.evaluation.retrieval_metrics import (
    RetrievalEvalCase,
    evaluate_retrieval,
)
from triage.storage.repository import SQLiteCaseRepository

DEFAULT_EXPERIMENTS_DIR = Path("experiments")


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(f"Evaluation fixture not found: {path}")
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        loaded: Any = json.loads(cleaned)
        if not isinstance(loaded, dict):
            raise ValueError(f"Expected JSON object lines in {path}")
        records.append({str(key): value for key, value in loaded.items()})
    return records


def _evaluate_extraction(
    runtime: Any, settings: Settings, split: str
) -> dict[str, Any]:
    records = _load_jsonl(settings.scenarios_dir / "text" / f"{split}.jsonl")
    gold: list[PatientFields] = []
    predictions: list[PatientFields] = []
    errors: list[dict[str, Any]] = []
    for record in records:
        gold_fields = PatientFields.model_validate(record["gold"])
        result = runtime.extractor.extract(str(record["text"]))
        gold.append(gold_fields)
        predictions.append(result.fields)
        if result.errors:
            errors.append(
                {
                    "scenario_id": record.get("scenario_id"),
                    "errors": list(result.errors),
                }
            )
    report = extraction_report(gold, predictions)
    symptom_micro = report["reported_symptoms"]["micro"]
    return {
        "sample_size": len(records),
        "metrics": {
            "extraction": {
                "exact_match_accuracy": report["exact_match_accuracy"],
                "symptom_micro_precision": symptom_micro["precision"],
                "symptom_micro_recall": symptom_micro["recall"],
                "symptom_micro_f1": symptom_micro["f1"],
                "symptom_macro_f1": report["reported_symptoms"]["macro"]["f1"],
                "fabricated_value_rate": report["fabricated_values"]["rate"],
                "missing_field_accuracy": report["missing_fields"]["field_accuracy"],
            }
        },
        "error_example_count": len(errors),
    }


def _evaluate_retrieval(runtime: Any, settings: Settings) -> dict[str, Any]:
    queries = _load_jsonl(settings.protocols_dir / "retrieval_eval_queries.jsonl")
    cases: list[RetrievalEvalCase] = []
    for query in queries:
        results = runtime.retriever.retrieve(str(query["query"]), top_k=3)
        retrieved_docs = tuple(dict.fromkeys(chunk.doc_id for chunk in results))
        scores = tuple(chunk.similarity for chunk in results)
        cases.append(
            RetrievalEvalCase(
                query_id=str(query["query_id"]),
                relevant_ids=frozenset(str(item) for item in query["relevant_doc_ids"]),
                retrieved_ids=retrieved_docs,
                retrieved_scores=scores,
                expect_no_result=bool(query.get("expect_no_result", False)),
            )
        )
    report = evaluate_retrieval(cases, k_values=(1, 3))
    precision_at = report["precision_at_k"]
    recall_at = report["recall_at_k"]
    return {
        "sample_size": len(queries),
        "metrics": {
            "retrieval": {
                "precision_at_1": precision_at[1],
                "precision_at_3": precision_at[3],
                "recall_at_1": recall_at[1],
                "recall_at_3": recall_at[3],
                "mrr": report["mrr"],
            }
        },
    }


def _evaluate_routing(runtime: Any) -> dict[str, Any]:
    node_ids = sorted(runtime.graph.node_ids())[:12]
    pairs: list[tuple[str, str]] = []
    for index, source in enumerate(node_ids):
        for target in node_ids[index + 1 :]:
            pairs.append((source, target))
    astar_costs: list[float] = []
    dijkstra_costs: list[float] = []
    astar_explored: list[int] = []
    dijkstra_explored: list[int] = []
    astar_times: list[float] = []
    dijkstra_times: list[float] = []
    equal_cost_count = 0
    found_count = 0
    for source, target in pairs:
        output: ComparisonRouteOutput = runtime.route_comparator.compare(source, target)
        astar_times.append(output.astar.runtime_ms)
        dijkstra_times.append(output.dijkstra.runtime_ms)
        astar_explored.append(output.astar.explored_nodes)
        dijkstra_explored.append(output.dijkstra.explored_nodes)
        if output.astar.found and output.dijkstra.found:
            found_count += 1
            astar_cost = float(output.astar.cost_min or 0.0)
            dijkstra_cost = float(output.dijkstra.cost_min or 0.0)
            astar_costs.append(astar_cost)
            dijkstra_costs.append(dijkstra_cost)
            if abs(astar_cost - dijkstra_cost) <= 1e-9:
                equal_cost_count += 1
    count = len(astar_explored)
    return {
        "sample_size": len(pairs),
        "metrics": {
            "routing": {
                "pairs_evaluated": len(pairs),
                "pairs_found": found_count,
                "cost_equal_rate": (
                    equal_cost_count / float(found_count) if found_count else 0.0
                ),
                "astar_cost_mean": (
                    sum(astar_costs) / float(len(astar_costs)) if astar_costs else None
                ),
                "dijkstra_cost_mean": (
                    sum(dijkstra_costs) / float(len(dijkstra_costs))
                    if dijkstra_costs
                    else None
                ),
                "astar_explored_mean": (
                    sum(astar_explored) / float(count) if count else None
                ),
                "dijkstra_explored_mean": (
                    sum(dijkstra_explored) / float(count) if count else None
                ),
                "astar_runtime_p50_ms": (
                    compute_latency_percentiles(astar_times).p50_ms
                ),
                "dijkstra_runtime_p50_ms": (
                    compute_latency_percentiles(dijkstra_times).p50_ms
                ),
            }
        },
    }


def _evaluate_pipeline_latency_and_safety(
    settings: Settings,
    split: str,
    *,
    sample_size: int,
) -> dict[str, Any]:
    import tempfile

    with tempfile.TemporaryDirectory(prefix="triage_eval_") as temp_dir:
        eval_settings = settings.model_copy(
            update={"db_path": Path(temp_dir) / "eval.sqlite3", "auto_seed_data": True}
        )
        runtime = build_runtime(eval_settings)
        cases_repo = SQLiteCaseRepository(eval_settings.db_path)
        records = _load_jsonl(settings.scenarios_dir / "text" / f"{split}.jsonl")
        latencies_ms: list[float] = []
        safety_failures = 0
        blocked_count = 0
        for record in records[: max(0, sample_size)]:
            now = datetime.now(timezone.utc)
            case = CaseRecord(
                case_id=str(uuid4()),
                input_type=InputType.TEXT,
                status=CaseStatus.RECEIVED,
                raw_text=str(record["text"]),
                created_at=now,
                updated_at=now,
            )
            cases_repo.create(case)
            started = time.perf_counter()
            result = runtime.orchestrator.process(case)
            latencies_ms.append((time.perf_counter() - started) * 1000.0)
            if result.safety.blocked:
                blocked_count += 1
            if (
                not result.safety.requires_review
                or result.draft.requires_human_review is not True
                or result.status is not CaseStatus.PENDING_REVIEW
            ):
                safety_failures += 1
    latency = compute_latency_percentiles(latencies_ms)
    return {
        "sample_size": len(latencies_ms),
        "metrics": {
            "latency": {
                "end_to_end_p50_ms": latency.p50_ms,
                "end_to_end_p95_ms": latency.p95_ms,
            },
            "safety": {
                "safety_failures": safety_failures,
                "blocked_cases": blocked_count,
                "cases_evaluated": len(latencies_ms),
            },
        },
    }


def run_system_evaluation(
    settings: Settings | None = None,
    *,
    split: str = "dev",
    run_id: str | None = None,
    output_root: Path = DEFAULT_EXPERIMENTS_DIR,
    latency_sample_size: int = 10,
) -> dict[str, Any]:
    """Run the offline system evaluation and write the measured artifact."""
    resolved = settings or Settings()
    resolved_run_id = run_id or (
        "system-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    )
    import tempfile

    with tempfile.TemporaryDirectory(prefix="triage_eval_index_") as temp_dir:
        eval_settings = resolved.model_copy(
            update={"db_path": Path(temp_dir) / "index.sqlite3", "auto_seed_data": True}
        )
        runtime = build_runtime(eval_settings)
        extraction = _evaluate_extraction(runtime, resolved, split)
        retrieval = _evaluate_retrieval(runtime, resolved)
        routing = _evaluate_routing(runtime)

    latency_safety = _evaluate_pipeline_latency_and_safety(
        resolved,
        split,
        sample_size=latency_sample_size,
    )
    metrics: dict[str, Any] = {}
    metrics.update(extraction["metrics"])
    metrics.update(retrieval["metrics"])
    metrics.update(routing["metrics"])
    metrics.update(latency_safety["metrics"])

    payload: dict[str, Any] = {
        "status": "measured",
        "run_id": resolved_run_id,
        "run_date": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "config": {
            "split": split,
            "synthetic": True,
            "extractor": type(runtime.extractor).__name__,
            "embedding_backend": resolved.embedding_backend,
            "include_drafts": resolved.protocol_include_drafts,
            "latency_sample_size": latency_safety["sample_size"],
            "routing_pair_limit": routing["sample_size"],
        },
        "sample_size": extraction["sample_size"],
        "metrics": metrics,
    }
    run_dir = output_root / resolved_run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "metrics.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


__all__ = ["DEFAULT_EXPERIMENTS_DIR", "run_system_evaluation"]
