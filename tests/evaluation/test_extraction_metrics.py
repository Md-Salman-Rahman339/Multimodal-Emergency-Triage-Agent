"""Hand-calculated tests for extraction metrics and zero-division handling."""

from __future__ import annotations

import pytest

from triage.core.enums import Breathing, Consciousness
from triage.core.exceptions import TriageValidationError
from triage.core.models import PatientFields
from triage.evaluation import (
    age_metrics,
    breathing_metrics,
    classification_metrics,
    compare_extraction_methods,
    consciousness_metrics,
    exact_match_metrics,
    extraction_report,
    fabricated_value_metrics,
    location_metrics,
    missing_field_metrics,
    precision_recall_f1,
    safe_divide,
    symptom_metrics,
)


def _fields(**kwargs: object) -> PatientFields:
    return PatientFields(**kwargs)  # type: ignore[arg-type]


def test_safe_division_and_prf_zero_division() -> None:
    assert safe_divide(4.0, 2.0) == 2.0
    assert safe_divide(4.0, 0.0) == 0.0
    assert precision_recall_f1(0, 0, 0) == (0.0, 0.0, 0.0)
    p, r, f1 = precision_recall_f1(1, 1, 0)
    assert p == pytest.approx(0.5)
    assert r == 1.0
    assert f1 == pytest.approx(2.0 / 3.0)


def test_symptom_micro_macro_per_class_and_exact_set_hand_calculated() -> None:
    gold = [
        _fields(reported_symptoms=["fever"]),
        _fields(reported_symptoms=["fever"]),
        _fields(reported_symptoms=[]),
    ]
    pred = [
        _fields(reported_symptoms=["fever", "chest_pain"]),
        _fields(reported_symptoms=[]),
        _fields(reported_symptoms=[]),
    ]
    report = symptom_metrics(gold, pred)
    micro = report["micro"]
    assert micro["true_positives"] == 1
    assert micro["false_positives"] == 1
    assert micro["false_negatives"] == 1
    assert micro["precision"] == pytest.approx(0.5)
    assert micro["recall"] == pytest.approx(0.5)
    assert micro["f1"] == pytest.approx(0.5)
    macro = report["macro"]
    assert macro["precision"] == pytest.approx(0.5)
    assert macro["recall"] == pytest.approx(0.25)
    assert macro["f1"] == pytest.approx(1.0 / 3.0)
    assert report["exact_set_accuracy"] == pytest.approx(1.0 / 3.0)
    assert report["per_class"]["fever"]["tp"] == 1
    assert report["per_class"]["fever"]["fn"] == 1
    assert report["per_class"]["fever"]["fp"] == 0
    assert report["per_class"]["chest_pain"]["fp"] == 1
    assert report["per_class"]["chest_pain"]["precision"] == 0.0
    assert report["per_class"]["chest_pain"]["recall"] == 0.0
    assert report["per_class"]["chest_pain"]["f1"] == 0.0


def test_symptom_metrics_empty_inputs() -> None:
    report = symptom_metrics([], [])
    assert report["n"] == 0
    assert report["micro"]["precision"] == 0.0
    assert report["macro"]["f1"] == 0.0
    assert report["exact_set_accuracy"] == 0.0


def test_classification_metrics_hand_calculated_consciousness() -> None:
    gold = [
        _fields(consciousness=Consciousness.CONSCIOUS),
        _fields(consciousness=Consciousness.UNCONSCIOUS),
        _fields(consciousness=Consciousness.UNKNOWN),
        _fields(consciousness=Consciousness.CONSCIOUS),
    ]
    pred = [
        _fields(consciousness=Consciousness.CONSCIOUS),
        _fields(consciousness=Consciousness.CONSCIOUS),
        _fields(consciousness=Consciousness.UNKNOWN),
        _fields(consciousness=Consciousness.UNCONSCIOUS),
    ]
    report = consciousness_metrics(gold, pred)
    assert report["accuracy"] == pytest.approx(0.5)
    assert report["per_class"]["conscious"]["tp"] == 1
    assert report["per_class"]["conscious"]["fp"] == 1
    assert report["per_class"]["conscious"]["fn"] == 1
    assert report["per_class"]["unconscious"]["tp"] == 0
    assert report["per_class"]["unconscious"]["fp"] == 1
    assert report["per_class"]["unconscious"]["fn"] == 1
    assert report["per_class"]["unknown"]["tp"] == 1
    # macro over all three labels: conscious f1=0.5, unknown f1=1.0, others 0
    assert report["macro"]["f1"] == pytest.approx(0.5)


def test_breathing_metrics_and_classification_validation() -> None:
    gold = [
        _fields(breathing=Breathing.NORMAL),
        _fields(breathing=Breathing.DIFFICULT),
    ]
    pred = [
        _fields(breathing=Breathing.NORMAL),
        _fields(breathing=Breathing.ABSENT),
    ]
    report = breathing_metrics(gold, pred)
    assert report["accuracy"] == pytest.approx(0.5)
    with pytest.raises(TriageValidationError):
        classification_metrics(["a"], ["a", "b"], ["a"])
    empty = classification_metrics([], [], [])
    assert empty["accuracy"] == 0.0
    assert empty["macro"]["f1"] == 0.0


def test_age_metrics_exact_present_and_null_handling() -> None:
    gold = [
        _fields(age_years=None),
        _fields(age_years=25),
        _fields(age_years=25),
        _fields(age_years=None),
    ]
    pred = [
        _fields(age_years=None),
        _fields(age_years=25),
        _fields(age_years=30),
        _fields(age_years=40),
    ]
    report = age_metrics(gold, pred)
    assert report["exact_accuracy"] == pytest.approx(0.5)
    assert report["present_count"] == 2
    assert report["present_accuracy"] == pytest.approx(0.5)
    assert report["null_count"] == 2
    assert report["null_accuracy"] == pytest.approx(0.5)
    empty = age_metrics([], [])
    assert empty["exact_accuracy"] == 0.0
    assert empty["present_accuracy"] == 0.0


def test_location_metrics_hand_calculated() -> None:
    gold = [
        _fields(location_text="a", location_node_id="n1"),
        _fields(),
        _fields(location_text="b"),
    ]
    pred = [
        _fields(location_text="a", location_node_id="n1"),
        _fields(location_text="x"),
        _fields(location_text="b", location_node_id="n2"),
    ]
    report = location_metrics(gold, pred)
    assert report["text_exact_accuracy"] == pytest.approx(2.0 / 3.0)
    assert report["node_exact_accuracy"] == pytest.approx(2.0 / 3.0)
    assert report["node_present_count"] == 1
    assert report["node_present_accuracy"] == 1.0
    assert report["node_null_count"] == 2
    assert report["node_null_accuracy"] == pytest.approx(0.5)


def test_missing_field_metrics_hand_calculated() -> None:
    gold = [
        _fields(),
        _fields(
            location_text="a",
            location_node_id="n1",
            reported_symptoms=["fever"],
            age_years=30,
            consciousness=Consciousness.CONSCIOUS,
            breathing=Breathing.NORMAL,
        ),
    ]
    pred = [
        _fields(reported_symptoms=["fever"], age_years=30),
        _fields(
            location_text="a",
            location_node_id="n1",
            reported_symptoms=["fever"],
            age_years=30,
            consciousness=Consciousness.CONSCIOUS,
            breathing=Breathing.NORMAL,
        ),
    ]
    report = missing_field_metrics(gold, pred)
    assert report["exact_accuracy"] == pytest.approx(0.5)
    assert report["field_accuracy"] == pytest.approx(0.8)
    assert report["per_field"]["location"]["accuracy"] == 1.0
    assert report["per_field"]["reported_symptoms"]["accuracy"] == pytest.approx(0.5)
    assert report["per_field"]["age_years"]["accuracy"] == pytest.approx(0.5)
    assert report["per_field"]["consciousness"]["accuracy"] == 1.0
    assert report["per_field"]["breathing"]["accuracy"] == 1.0


def test_fabricated_value_rate_hand_calculated() -> None:
    gold = [_fields(reported_symptoms=["fever"])]
    pred = [
        _fields(
            reported_symptoms=["fever", "chest_pain"],
            age_years=45,
            consciousness=Consciousness.UNCONSCIOUS,
            breathing=Breathing.DIFFICULT,
            location_text="Mirpur 10",
            location_node_id="mirpur_10",
        )
    ]
    report = fabricated_value_metrics(gold, pred)
    assert report["fabricated_count"] == 6
    assert report["predicted_value_count"] == 7
    assert report["rate"] == pytest.approx(6.0 / 7.0)
    assert report["by_field"] == {
        "age_years": 1,
        "consciousness": 1,
        "breathing": 1,
        "location_text": 1,
        "location_node_id": 1,
        "reported_symptoms": 1,
    }
    empty = fabricated_value_metrics([_fields()], [_fields()])
    assert empty["fabricated_count"] == 0
    assert empty["predicted_value_count"] == 0
    assert empty["rate"] == 0.0
    perfect = fabricated_value_metrics(
        [_fields(reported_symptoms=["fever"], age_years=20)],
        [_fields(reported_symptoms=["fever"], age_years=20)],
    )
    assert perfect["rate"] == 0.0
    assert perfect["fabricated_count"] == 0


def test_exact_match_metrics_and_order_independence() -> None:
    gold = [
        _fields(
            location_text="a",
            location_node_id="n1",
            reported_symptoms=["fever", "chest_pain"],
            age_years=30,
            consciousness=Consciousness.CONSCIOUS,
            breathing=Breathing.NORMAL,
        ),
        _fields(reported_symptoms=["fever"]),
    ]
    pred = [
        _fields(
            location_text="a",
            location_node_id="n1",
            reported_symptoms=["chest_pain", "fever"],
            age_years=30,
            consciousness=Consciousness.CONSCIOUS,
            breathing=Breathing.NORMAL,
        ),
        _fields(reported_symptoms=["headache"]),
    ]
    report = exact_match_metrics(gold, pred)
    assert report["matched"] == 1
    assert report["accuracy"] == pytest.approx(0.5)


def test_extraction_report_contains_all_sections_and_zero_division_guard() -> None:
    report = extraction_report([], [])
    assert report["n"] == 0
    for key in (
        "reported_symptoms",
        "consciousness",
        "breathing",
        "age_years",
        "location",
        "missing_fields",
        "fabricated_values",
        "exact_match",
        "exact_match_accuracy",
    ):
        assert key in report
    assert report["exact_match_accuracy"] == 0.0


def test_compare_extraction_methods_and_alignment_errors() -> None:
    gold = [_fields(reported_symptoms=["fever"], age_years=None)]
    regex = [_fields(reported_symptoms=["fever"], age_years=None)]
    llm = [_fields(reported_symptoms=["fever", "chest_pain"], age_years=45)]
    reports = compare_extraction_methods(gold, {"regex": regex, "llm": llm})
    assert set(reports) == {"llm", "regex"}
    assert reports["regex"]["fabricated_values"]["rate"] == 0.0
    assert reports["llm"]["fabricated_values"]["fabricated_count"] == 2
    assert reports["regex"]["exact_match_accuracy"] == 1.0
    assert reports["llm"]["exact_match_accuracy"] == 0.0
    with pytest.raises(TriageValidationError):
        compare_extraction_methods(gold, {})
    with pytest.raises(TriageValidationError):
        extraction_report(gold, [])
