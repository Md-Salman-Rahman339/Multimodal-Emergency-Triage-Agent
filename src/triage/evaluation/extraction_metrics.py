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

from collections.abc import Mapping, Sequence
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


MISSING_FIELD_KEYS: tuple[str, ...] = (
    "location",
    "reported_symptoms",
    "age_years",
    "consciousness",
    "breathing",
)


def missing_field_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Evaluate canonical ``missing_fields`` detection with per-key accuracy."""
    _validate_alignment(gold, pred)
    n = len(gold)
    exact = 0
    per_key: dict[str, dict[str, int | float]] = {
        key: {"correct": 0, "total": 0, "accuracy": 0.0}
        for key in MISSING_FIELD_KEYS
    }
    total_correct = 0
    total_checks = 0
    for gold_fields, pred_fields in zip(gold, pred, strict=True):
        gold_missing = set(gold_fields.missing_fields)
        pred_missing = set(pred_fields.missing_fields)
        if gold_missing == pred_missing:
            exact += 1
        for key in MISSING_FIELD_KEYS:
            is_correct = (key in gold_missing) == (key in pred_missing)
            bucket = per_key[key]
            bucket["total"] = int(bucket["total"]) + 1
            if is_correct:
                bucket["correct"] = int(bucket["correct"]) + 1
                total_correct += 1
            total_checks += 1
    for key, bucket in per_key.items():
        bucket["accuracy"] = safe_divide(
            float(int(bucket["correct"])), float(int(bucket["total"]))
        )
    return {
        "n": n,
        "exact_accuracy": safe_divide(float(exact), float(n)),
        "field_accuracy": safe_divide(
            float(total_correct), float(total_checks)
        ),
        "per_field": per_key,
    }


def fabricated_value_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Measure predicted values unsupported by gold (fabricated-value rate).

    Denominator: total predicted non-missing values across age, consciousness,
    breathing, location text/node and individual predicted symptoms. A prediction
    is fabricated when the gold value is missing/unknown (or the predicted symptom
    code is absent from gold). Zero predictions yields rate 0.0.
    """
    _validate_alignment(gold, pred)
    by_field: dict[str, int] = {
        "age_years": 0,
        "consciousness": 0,
        "breathing": 0,
        "location_text": 0,
        "location_node_id": 0,
        "reported_symptoms": 0,
    }
    predicted_total = 0
    fabricated_total = 0
    for gold_fields, pred_fields in zip(gold, pred, strict=True):
        if pred_fields.age_years is not None:
            predicted_total += 1
            if gold_fields.age_years is None:
                by_field["age_years"] += 1
                fabricated_total += 1
        if pred_fields.consciousness is not Consciousness.UNKNOWN:
            predicted_total += 1
            if gold_fields.consciousness is Consciousness.UNKNOWN:
                by_field["consciousness"] += 1
                fabricated_total += 1
        if pred_fields.breathing is not Breathing.UNKNOWN:
            predicted_total += 1
            if gold_fields.breathing is Breathing.UNKNOWN:
                by_field["breathing"] += 1
                fabricated_total += 1
        if pred_fields.location_text is not None:
            predicted_total += 1
            if gold_fields.location_text is None:
                by_field["location_text"] += 1
                fabricated_total += 1
        if pred_fields.location_node_id is not None:
            predicted_total += 1
            if gold_fields.location_node_id is None:
                by_field["location_node_id"] += 1
                fabricated_total += 1
        gold_symptoms = set(gold_fields.reported_symptoms)
        for code in pred_fields.reported_symptoms:
            predicted_total += 1
            if code not in gold_symptoms:
                by_field["reported_symptoms"] += 1
                fabricated_total += 1
    return {
        "fabricated_count": fabricated_total,
        "predicted_value_count": predicted_total,
        "rate": safe_divide(float(fabricated_total), float(predicted_total)),
        "by_field": by_field,
    }


def _exact_match(gold_fields: PatientFields, pred_fields: PatientFields) -> bool:
    return (
        gold_fields.location_text == pred_fields.location_text
        and gold_fields.location_node_id == pred_fields.location_node_id
        and set(gold_fields.reported_symptoms) == set(pred_fields.reported_symptoms)
        and gold_fields.age_years == pred_fields.age_years
        and gold_fields.consciousness is pred_fields.consciousness
        and gold_fields.breathing is pred_fields.breathing
    )


def exact_match_metrics(
    gold: Sequence[PatientFields], pred: Sequence[PatientFields]
) -> dict[str, Any]:
    """Evaluate full-record exact match across all extracted fields."""
    _validate_alignment(gold, pred)
    matched = sum(
        1
        for gold_fields, pred_fields in zip(gold, pred, strict=True)
        if _exact_match(gold_fields, pred_fields)
    )
    return {
        "n": len(gold),
        "matched": matched,
        "accuracy": safe_divide(float(matched), float(len(gold))),
    }


def compare_extraction_methods(
    gold: Sequence[PatientFields],
    predictions: Mapping[str, Sequence[PatientFields]],
) -> dict[str, dict[str, Any]]:
    """Return a full extraction report for each named extraction method."""
    if not predictions:
        raise TriageValidationError("At least one method prediction set is required.")
    reports: dict[str, dict[str, Any]] = {}
    for method in sorted(predictions):
        reports[method] = extraction_report(gold, predictions[method])
    return reports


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
        "missing_fields": missing_field_metrics(gold, pred),
        "fabricated_values": fabricated_value_metrics(gold, pred),
        "exact_match": exact_match_metrics(gold, pred),
        "exact_match_accuracy": exact_match_metrics(gold, pred)["accuracy"],
    }


__all__ = [
    "MISSING_FIELD_KEYS",
    "age_metrics",
    "breathing_metrics",
    "classification_metrics",
    "compare_extraction_methods",
    "consciousness_metrics",
    "exact_match_metrics",
    "extraction_report",
    "fabricated_value_metrics",
    "location_metrics",
    "missing_field_metrics",
    "precision_recall_f1",
    "safe_divide",
    "symptom_metrics",
]
