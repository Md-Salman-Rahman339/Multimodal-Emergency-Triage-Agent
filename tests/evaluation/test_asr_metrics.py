"""Hand-calculated tests for normalized WER evaluation."""

from __future__ import annotations

import pytest

from triage.core.exceptions import TriageValidationError
from triage.evaluation import (
    aggregate_wer,
    compute_wer,
    evaluate_clip,
    evaluate_manifest,
    group_wer,
    normalize_for_wer,
    word_error_counts,
)


def test_normalize_for_wer_policy() -> None:
    raw = "  রোগীর বয়স ২৫ বছর, শ্বাস নিতে কষ্ট হচ্ছে। ABC ۱۲۳  "
    normalized = normalize_for_wer(raw)
    assert normalized == "রোগীর বয়স 25 বছর শ্বাস নিতে কষ্ট হচ্ছে abc 123"
    assert normalize_for_wer("Mirpur-10,  Chest   PAIN!") == "mirpur 10 chest pain"
    assert normalize_for_wer("এক..দুই...তিন") == "এক দুই তিন"
    assert normalize_for_wer("") == ""


def test_hand_calculated_wer_and_counts() -> None:
    counts = word_error_counts("a b c d", "a x c")
    assert counts.substitutions == 1
    assert counts.deletions == 1
    assert counts.insertions == 0
    assert counts.hits == 2
    assert counts.reference_words == 4
    assert counts.hypothesis_words == 3
    assert counts.wer == pytest.approx(0.5)
    assert compute_wer("a b c d", "a x c") == pytest.approx(0.5)


def test_hand_calculated_insertions_deletions_substitutions() -> None:
    assert compute_wer("a b", "a b c") == pytest.approx(0.5)
    assert compute_wer("a b c", "a c") == pytest.approx(1.0 / 3.0)
    assert compute_wer("a b", "a x") == pytest.approx(0.5)
    assert compute_wer("a b", "a b") == 0.0
    assert compute_wer("a b", "") == pytest.approx(1.0)


def test_empty_reference_has_undefined_wer_not_zero_division() -> None:
    counts = word_error_counts("", "a b")
    assert counts.reference_words == 0
    assert counts.insertions == 2
    assert counts.wer is None
    assert compute_wer("", "a b") is None
    assert compute_wer("   ", "") is None


def test_normalization_makes_bangla_punctuation_and_digits_equivalent() -> None:
    reference = "রোগীর বয়স ২৫ বছর, শ্বাস নিতে কষ্ট হচ্ছে।"
    hypothesis = "রোগীর বয়স 25 বছর শ্বাস নিতে কষ্ট হচ্ছে"
    assert compute_wer(reference, hypothesis) == 0.0
    assert compute_wer("ABC DEF", "abc def!") == 0.0


def test_evaluate_clip_retains_metadata_and_counts() -> None:
    result = evaluate_clip(
        "aud-0001",
        "a b c d",
        "a x c",
        language="bangla",
        condition="noisy",
    )
    assert result.audio_id == "aud-0001"
    assert result.wer == pytest.approx(0.5)
    assert result.normalized_reference == "a b c d"
    assert result.normalized_hypothesis == "a x c"
    assert result.language == "bangla"
    assert result.condition == "noisy"
    assert result.reference_words == 4


def test_aggregate_wer_hand_calculated_with_empty_reference() -> None:
    first = evaluate_clip("a", "a b c d", "a x c", language="bangla")
    second = evaluate_clip("b", "a b", "a b", language="bangla")
    empty = evaluate_clip("c", "", "x", language="bangla")
    aggregate = aggregate_wer([first, second, empty])
    assert aggregate.count == 3
    assert aggregate.valid_count == 2
    assert aggregate.mean_wer == pytest.approx(0.25)
    assert aggregate.median_wer == pytest.approx(0.25)
    assert aggregate.min_wer == 0.0
    assert aggregate.max_wer == pytest.approx(0.5)
    assert aggregate.total_substitutions == 1
    assert aggregate.total_deletions == 1
    assert aggregate.total_insertions == 0
    assert aggregate.total_reference_words == 6
    assert aggregate.corpus_wer == pytest.approx(2.0 / 6.0)
    empty_aggregate = aggregate_wer([])
    assert empty_aggregate.mean_wer is None
    assert empty_aggregate.corpus_wer is None


def test_group_wer_by_language_and_condition() -> None:
    results = [
        evaluate_clip("a", "a b", "a b", language="bangla", condition="clean"),
        evaluate_clip("b", "a b", "a x", language="bangla", condition="noisy"),
        evaluate_clip("c", "a b", "a b", language="english", condition="clean"),
        evaluate_clip("d", "a b", "a b", language=None, condition=None),
    ]
    by_language = group_wer(results, by="language")
    assert set(by_language) == {"bangla", "english", "unknown"}
    assert by_language["bangla"].mean_wer == pytest.approx(0.25)
    assert by_language["english"].mean_wer == 0.0
    by_condition = group_wer(results, by="condition")
    assert set(by_condition) == {"clean", "noisy", "unknown"}
    assert by_condition["clean"].count == 2
    assert by_condition["noisy"].mean_wer == pytest.approx(0.5)
    with pytest.raises(TriageValidationError):
        group_wer(results, by="bad")  # type: ignore[arg-type]


def test_evaluate_manifest_reports_overall_language_and_condition_groups() -> None:
    records = [
        {
            "audio_id": "aud-0001",
            "gold_transcript": "a b c d",
            "language": "bangla",
            "condition": "clean",
        },
        {
            "audio_id": "aud-0002",
            "gold_transcript": "a b",
            "language": "english",
            "condition": "noisy",
        },
    ]
    report = evaluate_manifest(records, {"aud-0001": "a x c", "aud-0002": "a b"})
    assert report["overall"].count == 2
    assert report["overall"].corpus_wer == pytest.approx(2.0 / 6.0)
    assert report["by_language"]["bangla"].mean_wer == pytest.approx(0.5)
    assert report["by_condition"]["noisy"].mean_wer == 0.0
    with pytest.raises(TriageValidationError):
        evaluate_manifest(records, {"aud-0001": "a b"})
