"""Extraction evaluation metrics: per-field precision, recall, F1 and exact match.

Responsibilities (M2-11):
- Symptom set micro/macro precision, recall, F1 and exact-set accuracy.
- Per-class consciousness and breathing precision/recall/F1 and accuracy.
- Age and location exact accuracy with explicit null handling.
- Missing-field accuracy, overall exact-match accuracy and fabricated-value rate
  (extended by the same module).
- Zero-division safe: every rate with a zero denominator is defined explicitly.
- Predictions and gold labels are validated to have equal length before use.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from triage.core.enums import Breathing, Consciousness
from triage.core.exceptions import TriageValidationError
from triage.core.models import PatientFields


def _validate_alignment(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> None:
    if len(gold) != len(pred):
        raise TriageValidationError(
            f"Gold and prediction lengths must match ({len(gold)} != {len(pred)})."
        )


def safe_divide(numerator: float, denominator: float) -> float:
    """Divide or return 0.0 when the denominator is zero."""
    return numerator / denominator if denominator != 0.0 else 0.0


def precision_recall_f1(
    true_positives: int, false_positives: int, false_negatives: int
) -> tuple[float, float, float]:
    """Compute precision, recall and F1 with zero-division safe definitions."""
    precision = safe_divide(
        float(true_positives), float(true_positives + false_positives)
    )
    recall = safe_divide(
        float(true_positives), float(true_positives + false_negatives)
    )
    f1 = safe_divide(2.0 * precision * recall, precision + recall)
    return precision, recall, f1


def symptom_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Evaluate symptom set extraction with micro/macro/per-class metrics."""
    _validate_alignment(gold, pred)
    tp_all = fp_all = fn_all = 0
    exact_sets = 0
    per_class_counts: dict[str, dict[str, int]] = {}
    for gold_fields, pred_fields in zip(gold, pred, strict=True):
        gold_set = set(gold_fields.reported_symptoms)
        pred_set = set(pred_fields.reported_symptoms)
        if gold_set == pred_set:
            exact_sets += 1
        tp_all += len(gold_set & pred_set)
        fp_all += len(pred_set - gold_set)
        fn_all += len(gold_set - pred_set)
        for code in sorted(gold_set | pred_set):
            bucket = per_class_counts.setdefault(
                code, {"tp": 0, "fp": 0, "fn": 0}
            )
            if code in gold_set and code in pred_set:
                bucket["tp"] += 1
            elif code in pred_set:
                bucket["fp"] += 1
            else:
                bucket["fn"] += 1

    micro_p, micro_r, micro_f1 = precision_recall_f1(tp_all, fp_all, fn_all)
    per_class: dict[str, dict[str, float | int]] = {}
    for code, counts in sorted(per_class_counts.items()):
        p, r, f1 = precision_recall_f1(
            counts["tp"], counts["fp"], counts["fn"]
        )
        per_class[code] = {
            **counts,
            "precision": p,
            "recall": r,
            "f1": f1,
        }
    if per_class:
        macro_p = sum(float(v["precision"]) for v in per_class.values()) / len(per_class)
        macro_r = sum(float(v["recall"]) for v in per_class.values()) / len(per_class)
        macro_f1 = sum(float(v["f1"]) for v in per_class.values()) / len(per_class)
    else:
        macro_p = macro_r = macro_f1 = 0.0
    n = len(gold)
    return {
        "n": n,
        "micro": {
            "precision": micro_p,
            "recall": micro_r,
            "f1": micro_f1,
            "true_positives": tp_all,
            "false_positives": fp_all,
            "false_negatives": fn_all,
        },
        "macro": {
            "precision": macro_p,
            "recall": macro_r,
            "f1": macro_f1,
        },
        "exact_set_accuracy": safe_divide(float(exact_sets), float(n)),
        "per_class": per_class,
    }


def classification_metrics(
    gold_labels: Sequence[str],
    pred_labels: Sequence[str],
    labels: Sequence[str],
) -> dict[str, Any]:
    """Compute per-class and aggregate P/R/F1/accuracy for a categorical field."""
    if len(gold_labels) != len(pred_labels):
        raise TriageValidationError("Gold and prediction label lengths must match.")
    n = len(gold_labels)
    per_class: dict[str, dict[str, float | int]] = {}
    total_tp = total_fp = total_fn = 0
    for label in labels:
        tp = sum(
            1
            for g, p in zip(gold_labels, pred_labels, strict=True)
            if g == label and p == label
        )
        fp = sum(
            1
            for g, p in zip(gold_labels, pred_labels, strict=True)
            if g != label and p == label
        )
        fn = sum(
            1
            for g, p in zip(gold_labels, pred_labels, strict=True)
            if g == label and p != label
        )
        p, r, f1 = precision_recall_f1(tp, fp, fn)
        per_class[label] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": p,
            "recall": r,
            "f1": f1,
        }
        total_tp += tp
        total_fp += fp
        total_fn += fn
    macro_p = (
        sum(float(v["precision"]) for v in per_class.values()) / len(per_class)
        if per_class
        else 0.0
    )
    macro_r = (
        sum(float(v["recall"]) for v in per_class.values()) / len(per_class)
        if per_class
        else 0.0
    )
    macro_f1 = (
        sum(float(v["f1"]) for v in per_class.values()) / len(per_class)
        if per_class
        else 0.0
    )
    micro_p, micro_r, micro_f1 = precision_recall_f1(
        total_tp, total_fp, total_fn
    )
    accuracy = safe_divide(
        float(
            sum(
                1
                for g, p in zip(gold_labels, pred_labels, strict=True)
                if g == p
            )
        ),
        float(n),
    )
    return {
        "n": n,
        "accuracy": accuracy,
        "macro": {"precision": macro_p, "recall": macro_r, "f1": macro_f1},
        "micro": {"precision": micro_p, "recall": micro_r, "f1": micro_f1},
        "per_class": per_class,
    }


def consciousness_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    _validate_alignment(gold, pred)
    labels = [member.value for member in Consciousness]
    return classification_metrics(
        [fields.consciousness.value for fields in gold],
        [fields.consciousness.value for fields in pred],
        labels,
    )


def breathing_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    _validate_alignment(gold, pred)
    labels = [member.value for member in Breathing]
    return classification_metrics(
        [fields.breathing.value for fields in gold],
        [fields.breathing.value for fields in pred],
        labels,
    )


def age_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Age exact accuracy with explicit null / present subsets."""
    _validate_alignment(gold, pred)
    n = len(gold)
    exact = sum(1 for g, p in zip(gold, pred, strict=True) if g.age_years == p.age_years)
    present = [
        (g.age_years, p.age_years)
        for g, p in zip(gold, pred, strict=True)
        if g.age_years is not None
    ]
    present_correct = sum(1 for gv, pv in present if gv == pv)
    null_cases = [
        (g.age_years, p.age_years)
        for g, p in zip(gold, pred, strict=True)
        if g.age_years is None
    ]
    null_correct = sum(1 for _gv, pv in null_cases if pv is None)
    return {
        "n": n,
        "exact_accuracy": safe_divide(float(exact), float(n)),
        "present_count": len(present),
        "present_accuracy": safe_divide(float(present_correct), float(len(present))),
        "null_count": len(null_cases),
        "null_accuracy": safe_divide(float(null_correct), float(len(null_cases))),
    }


def location_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Location text/node accuracy including explicit null handling."""
    _validate_alignment(gold, pred)
    n = len(gold)
    text_exact = sum(
        1 for g, p in zip(gold, pred, strict=True) if g.location_text == p.location_text
    )
    node_exact = sum(
        1
        for g, p in zip(gold, pred, strict=True)
        if g.location_node_id == p.location_node_id
    )
    known_nodes = [
        (g.location_node_id, p.location_node_id)
        for g, p in zip(gold, pred, strict=True)
        if g.location_node_id is not None
    ]
    node_present = sum(1 for gv, pv in known_nodes if gv == pv)
    null_nodes = [
        (g.location_node_id, p.location_node_id)
        for g, p in zip(gold, pred, strict=True)
        if g.location_node_id is None
    ]
    node_null = sum(1 for _gv, pv in null_nodes if pv is None)
    return {
        "n": n,
        "text_exact_accuracy": safe_divide(float(text_exact), float(n)),
        "node_exact_accuracy": safe_divide(float(node_exact), float(n)),
        "node_present_count": len(known_nodes),
        "node_present_accuracy": safe_divide(
            float(node_present), float(len(known_nodes))
        ),
        "node_null_count": len(null_nodes),
        "node_null_accuracy": safe_divide(float(node_null), float(len(null_nodes))),
    }


def extraction_report(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Build the complete extraction report for aligned gold/pred fields."""
    _validate_alignment(gold, pred)
    return {
        "n": len(gold),
        "reported_symptoms": symptom_metrics(gold, pred),
        "consciousness": consciousness_metrics(gold, pred),
        "breathing": breathing_metrics(gold, pred),
        "age_years": age_metrics(gold, pred),
        "location": location_metrics(gold, pred),
    }


__all__ = [
    "age_metrics",
    "breathing_metrics",
    "classification_metrics",
    "consciousness_metrics",
    "extraction_report",
    "location_metrics",
    "precision_recall_f1",
    "safe_divide",
    "symptom_metrics",
]
