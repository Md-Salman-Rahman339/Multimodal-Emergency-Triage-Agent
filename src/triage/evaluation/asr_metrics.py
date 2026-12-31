"""Normalized word error rate (WER) evaluation using JiWER.

Policy (applied identically to reference and hypothesis):
1. Unicode NFC normalization.
2. Bengali, Arabic-Indic and Extended Arabic-Indic digits mapped to ASCII.
3. Latin text lowercased.
4. Punctuation replaced with spaces (danda, commas, periods, quotes, etc.).
5. Whitespace collapsed and trimmed.

WER is word-level: ``(S + D + I) / N`` where ``N`` is reference word count.
Character error rate (CER) is intentionally not claimed by this module. Empty
references have undefined WER and return ``None`` rather than dividing by zero.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import jiwer

from triage.core.exceptions import TriageValidationError

_DIGIT_TRANSLATION: dict[int, str] = {}
for _offset in range(10):
    _DIGIT_TRANSLATION[0x09E6 + _offset] = str(_offset)
    _DIGIT_TRANSLATION[0x0660 + _offset] = str(_offset)
    _DIGIT_TRANSLATION[0x06F0 + _offset] = str(_offset)

_NON_TOKEN_RE = re.compile(r"[^\w\s\u0980-\u09ff]", re.UNICODE)


def normalize_for_wer(text: str) -> str:
    """Normalize reference/hypothesis text for word error rate computation."""
    if not isinstance(text, str):
        raise TriageValidationError("WER text must be a string.")
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.translate(_DIGIT_TRANSLATION)
    normalized = _NON_TOKEN_RE.sub(" ", normalized)
    normalized = normalized.lower()
    return " ".join(normalized.split())


@dataclass(frozen=True)
class WordErrorCounts:
    """Word-level alignment counts; ``wer`` is ``None`` for empty references."""

    substitutions: int
    deletions: int
    insertions: int
    hits: int
    reference_words: int
    hypothesis_words: int

    @property
    def error_count(self) -> int:
        return self.substitutions + self.deletions + self.insertions

    @property
    def wer(self) -> float | None:
        if self.reference_words == 0:
            return None
        return self.error_count / float(self.reference_words)


def word_error_counts(reference: str, hypothesis: str) -> WordErrorCounts:
    """Align normalized reference/hypothesis words and return S/D/I counts."""
    ref_norm = normalize_for_wer(reference)
    hyp_norm = normalize_for_wer(hypothesis)
    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()
    if not ref_words:
        return WordErrorCounts(
            substitutions=0,
            deletions=0,
            insertions=len(hyp_words),
            hits=0,
            reference_words=0,
            hypothesis_words=len(hyp_words),
        )
    output = jiwer.process_words(ref_norm, hyp_norm)
    return WordErrorCounts(
        substitutions=int(output.substitutions),
        deletions=int(output.deletions),
        insertions=int(output.insertions),
        hits=int(output.hits),
        reference_words=len(ref_words),
        hypothesis_words=len(hyp_words),
    )


def compute_wer(reference: str, hypothesis: str) -> float | None:
    """Compute normalized WER, or ``None`` when the reference is empty."""
    return word_error_counts(reference, hypothesis).wer


@dataclass(frozen=True)
class ClipWerResult:
    """Per-clip WER result with metadata for grouping."""

    audio_id: str
    reference: str
    hypothesis: str
    normalized_reference: str
    normalized_hypothesis: str
    wer: float | None
    substitutions: int
    deletions: int
    insertions: int
    reference_words: int
    hypothesis_words: int
    language: str | None = None
    condition: str | None = None


def evaluate_clip(
    audio_id: str,
    reference: str,
    hypothesis: str,
    *,
    language: str | None = None,
    condition: str | None = None,
) -> ClipWerResult:
    """Evaluate one clip and retain normalized text plus counts."""
    counts = word_error_counts(reference, hypothesis)
    return ClipWerResult(
        audio_id=audio_id,
        reference=reference,
        hypothesis=hypothesis,
        normalized_reference=normalize_for_wer(reference),
        normalized_hypothesis=normalize_for_wer(hypothesis),
        wer=counts.wer,
        substitutions=counts.substitutions,
        deletions=counts.deletions,
        insertions=counts.insertions,
        reference_words=counts.reference_words,
        hypothesis_words=counts.hypothesis_words,
        language=language,
        condition=condition,
    )


@dataclass(frozen=True)
class WerAggregate:
    """Aggregate WER statistics for a group of clips."""

    count: int
    valid_count: int
    mean_wer: float | None
    median_wer: float | None
    min_wer: float | None
    max_wer: float | None
    total_substitutions: int
    total_deletions: int
    total_insertions: int
    total_reference_words: int
    corpus_wer: float | None


def aggregate_wer(results: Sequence[ClipWerResult]) -> WerAggregate:
    """Aggregate clip WERs with explicit empty/undefined handling."""
    valid = [item for item in results if item.wer is not None]
    values = [float(item.wer) for item in valid if item.wer is not None]
    total_s = sum(item.substitutions for item in valid)
    total_d = sum(item.deletions for item in valid)
    total_i = sum(item.insertions for item in valid)
    total_ref = sum(item.reference_words for item in valid)
    corpus_wer = (
        (total_s + total_d + total_i) / float(total_ref) if total_ref > 0 else None
    )
    return WerAggregate(
        count=len(results),
        valid_count=len(valid),
        mean_wer=statistics.fmean(values) if values else None,
        median_wer=statistics.median(values) if values else None,
        min_wer=min(values) if values else None,
        max_wer=max(values) if values else None,
        total_substitutions=total_s,
        total_deletions=total_d,
        total_insertions=total_i,
        total_reference_words=total_ref,
        corpus_wer=corpus_wer,
    )


def group_wer(
    results: Sequence[ClipWerResult],
    *,
    by: Literal["language", "condition"],
) -> dict[str, WerAggregate]:
    """Group clip WER results by ``language`` or ``condition``."""
    if by not in {"language", "condition"}:
        raise TriageValidationError("by must be 'language' or 'condition'.")
    groups: dict[str, list[ClipWerResult]] = {}
    for item in results:
        raw_key = item.language if by == "language" else item.condition
        key = (
            raw_key.strip()
            if isinstance(raw_key, str) and raw_key.strip()
            else "unknown"
        )
        groups.setdefault(key, []).append(item)
    return {key: aggregate_wer(groups[key]) for key in sorted(groups)}


def evaluate_manifest(
    records: Sequence[Mapping[str, Any]],
    hypotheses: Mapping[str, str],
) -> dict[str, Any]:
    """Evaluate manifest-style records against a mapping of audio_id -> hypothesis."""
    clip_results: list[ClipWerResult] = []
    for record in records:
        audio_id = str(record.get("audio_id", "")).strip()
        if not audio_id:
            raise TriageValidationError("Manifest record missing audio_id.")
        if audio_id not in hypotheses:
            raise TriageValidationError(
                f"Missing hypothesis for audio_id {audio_id!r}."
            )
        reference = str(record.get("gold_transcript", ""))
        language = record.get("language")
        condition = record.get("condition")
        clip_results.append(
            evaluate_clip(
                audio_id,
                reference,
                hypotheses[audio_id],
                language=str(language) if language is not None else None,
                condition=str(condition) if condition is not None else None,
            )
        )
    return {
        "overall": aggregate_wer(clip_results),
        "by_language": group_wer(clip_results, by="language"),
        "by_condition": group_wer(clip_results, by="condition"),
        "clips": clip_results,
    }


__all__ = [
    "ClipWerResult",
    "WerAggregate",
    "WordErrorCounts",
    "aggregate_wer",
    "compute_wer",
    "evaluate_clip",
    "evaluate_manifest",
    "group_wer",
    "normalize_for_wer",
    "word_error_counts",
]
