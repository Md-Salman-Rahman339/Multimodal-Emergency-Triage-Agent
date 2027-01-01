"""Parsing and display helpers for measured evaluation summaries.

No step in this module invents values. Absent metrics stay explicitly
"Not yet measured", and every displayed metric comes from the API payload.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import Any

from app.utils.formatting import NOT_MEASURED_LABEL, UNKNOWN_LABEL, display_unknown

# Ordered group definitions: (key, title, top-level key prefixes/aliases).
METRIC_GROUP_DEFINITIONS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("wer", "ASR WER", ("wer", "asr_wer", "word_error_rate", "asr")),
    (
        "extraction",
        "Extraction precision / recall / F1",
        (
            "extraction",
            "extraction_metrics",
            "extraction_precision",
            "extraction_recall",
            "extraction_f1",
            "fabricated_value_rate",
        ),
    ),
    (
        "retrieval",
        "Retrieval Precision@K / Recall@K / attribution",
        (
            "retrieval",
            "retrieval_metrics",
            "precision_at_k",
            "recall_at_k",
            "attribution",
            "rag",
        ),
    ),
    (
        "agent",
        "Tool-call accuracy and invalid rate",
        (
            "agent",
            "agent_metrics",
            "tool_call",
            "tool_calls",
            "tool_call_accuracy",
            "tool_call_invalid_rate",
        ),
    ),
    (
        "routing",
        "A* vs Dijkstra route cost / explored / runtime",
        (
            "routing",
            "routing_metrics",
            "astar",
            "dijkstra",
            "astar_vs_dijkstra",
            "route_cost",
            "explored_nodes",
        ),
    ),
    (
        "latency",
        "Latency p50 / p95",
        (
            "latency",
            "system_metrics",
            "latency_p50",
            "latency_p95",
            "p50",
            "p95",
            "percentile",
        ),
    ),
    (
        "safety",
        "Safety failures",
        (
            "safety",
            "safety_metrics",
            "safety_failures",
            "safety_violations",
        ),
    ),
)

_METADATA_ALIASES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Run ID", ("run_id", "id", "run")),
    ("Run date", ("run_date", "date", "created_at", "generated_at", "timestamp")),
    ("Config", ("config", "configuration")),
    ("Sample size", ("sample_size", "n", "num_samples", "sample_n")),
    ("Split", ("split", "dataset_split")),
    ("Commit", ("commit", "git_commit")),
    ("Model", ("model", "model_info", "model_name")),
)


def _metrics_payload(summary: Mapping[str, Any] | None) -> Mapping[str, Any]:
    if not isinstance(summary, Mapping):
        return {}
    metrics = summary.get("metrics")
    return metrics if isinstance(metrics, Mapping) else {}


def is_not_measured(summary: Mapping[str, Any] | None) -> bool:
    """Whether a summary payload represents the explicit not-measured state."""
    if not isinstance(summary, Mapping):
        return True
    if summary.get("status") == "not_measured":
        return True
    return not bool(_metrics_payload(summary))


def format_metric_value(value: Any) -> str:
    """Format one measured metric value without changing its meaning."""
    if value is None:
        return UNKNOWN_LABEL
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            return UNKNOWN_LABEL
        rendered = f"{value:.4f}".rstrip("0").rstrip(".")
        return rendered if rendered not in {"", "-0"} else "0"
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or UNKNOWN_LABEL
    if isinstance(value, (list, tuple)):
        return ", ".join(format_metric_value(item) for item in value)
    if isinstance(value, Mapping):
        try:
            return json.dumps(value, ensure_ascii=False, sort_keys=True)
        except (TypeError, ValueError):
            return UNKNOWN_LABEL
    return display_unknown(value)


def _flatten_metric_value(
    value: Any,
    *,
    prefix: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(value, Mapping):
        for key in sorted(value.keys(), key=str):
            key_text = str(key)
            nested_prefix = f"{prefix}.{key_text}" if prefix else key_text
            rows.extend(_flatten_metric_value(value[key], prefix=nested_prefix))
        return rows
    if prefix:
        rows.append(
            {
                "metric": prefix,
                "value": format_metric_value(value),
                "raw": value,
            }
        )
    return rows


def _matches_alias(key_lower: str, alias: str) -> bool:
    return (
        key_lower == alias
        or key_lower.startswith(f"{alias}_")
        or key_lower.endswith(f"_{alias}")
    )


def build_run_metadata_rows(
    summary: Mapping[str, Any] | None,
) -> list[dict[str, str]]:
    """Extract run metadata rows present in the measured summary payload."""
    if not isinstance(summary, Mapping):
        return []
    metrics = _metrics_payload(summary)
    required_labels = {"Run ID", "Run date", "Config", "Sample size"}
    rows: list[dict[str, str]] = []
    for label, aliases in _METADATA_ALIASES:
        value: Any = None
        found = False
        for source in (summary, metrics):
            for alias in aliases:
                if alias in source:
                    value = source[alias]
                    found = True
                    break
            if found:
                break
        if found:
            rows.append({"field": label, "value": format_metric_value(value)})
        elif label in required_labels:
            rows.append({"field": label, "value": UNKNOWN_LABEL})
    return rows


def extract_metric_groups(
    summary: Mapping[str, Any] | None,
) -> list[dict[str, Any]]:
    """Map measured metric payload keys into documented metric groups."""
    metrics = _metrics_payload(summary)
    used_keys: set[str] = set()
    groups: list[dict[str, Any]] = []
    for key, title, aliases in METRIC_GROUP_DEFINITIONS:
        rows: list[dict[str, Any]] = []
        for raw_key in sorted(metrics.keys(), key=str):
            raw_key_text = str(raw_key)
            if raw_key_text in used_keys:
                continue
            lowered = raw_key_text.lower()
            if any(_matches_alias(lowered, alias) for alias in aliases):
                used_keys.add(raw_key_text)
                rows.extend(
                    _flatten_metric_value(metrics[raw_key], prefix=raw_key_text)
                )
        groups.append({"key": key, "title": title, "rows": rows})
    other_rows: list[dict[str, Any]] = []
    for raw_key in sorted(metrics.keys(), key=str):
        raw_key_text = str(raw_key)
        if raw_key_text in used_keys:
            continue
        other_rows.extend(_flatten_metric_value(metrics[raw_key], prefix=raw_key_text))
    if other_rows:
        groups.append(
            {
                "key": "other",
                "title": "Other measured metrics",
                "rows": other_rows,
            }
        )
    return groups


def build_evaluation_overview(
    summary: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Build all evaluation page display values from the API summary."""
    not_measured = is_not_measured(summary)
    message: Any = None
    if isinstance(summary, Mapping):
        message = summary.get("message")
    status: Any = None
    if isinstance(summary, Mapping):
        status = summary.get("status")
    groups = extract_metric_groups(summary if not not_measured else None)
    metadata_rows = [] if not_measured else build_run_metadata_rows(summary)
    return {
        "not_measured": not_measured,
        "message": (
            str(message).strip()
            if isinstance(message, str) and message.strip()
            else "No evaluation run has been recorded."
        ),
        "status": str(status).strip()
        if isinstance(status, str) and status.strip()
        else None,
        "metadata_rows": metadata_rows,
        "groups": groups,
        "group_titles": [title for _, title, _ in METRIC_GROUP_DEFINITIONS],
        "has_any_metrics": any(group["rows"] for group in groups),
        "not_measured_label": NOT_MEASURED_LABEL,
    }


__all__ = [
    "METRIC_GROUP_DEFINITIONS",
    "build_evaluation_overview",
    "build_run_metadata_rows",
    "extract_metric_groups",
    "format_metric_value",
    "is_not_measured",
]
