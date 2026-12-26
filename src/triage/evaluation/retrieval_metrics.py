"""Retrieval evaluation metrics per ``docs/11_RAG_IMPLEMENTATION.md`` section 10.

Computes Precision@K, Recall@K, Mean Reciprocal Rank (MRR), source attribution
correctness, and separate no-result handling for out-of-scope queries. All
functions are pure, deterministic, and safe against zero-division edge cases.
"""

from __future__ import annotations

from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from typing import Any

from triage.core.exceptions import TriageValidationError


@dataclass(frozen=True)
class RetrievalEvalCase:
    """One labelled retrieval evaluation item (doc-level or chunk-level IDs)."""

    query_id: str
    relevant_ids: frozenset[str]
    retrieved_ids: tuple[str, ...]
    cited_ids: tuple[str, ...] = ()
    expect_no_result: bool = False
    retrieved_scores: tuple[float, ...] = ()


def precision_at_k(
    retrieved_ids: Sequence[str],
    relevant_ids: AbstractSet[str],
    k: int,
) -> float:
    """Compute Precision@K = (# unique relevant items in top K) / K."""
    if k < 1:
        raise TriageValidationError("k must be >= 1")
    top_k = retrieved_ids[:k]
    hits = sum(1 for item in dict.fromkeys(top_k) if item in relevant_ids)
    return hits / float(k)


def recall_at_k(
    retrieved_ids: Sequence[str],
    relevant_ids: AbstractSet[str],
    k: int,
) -> float:
    """Compute Recall@K = (# unique relevant items in top K) / (# relevant total).

    Returns ``0.0`` when ``relevant_ids`` is empty.
    """
    if k < 1:
        raise TriageValidationError("k must be >= 1")
    if not relevant_ids:
        return 0.0
    top_k = retrieved_ids[:k]
    hits = sum(1 for item in dict.fromkeys(top_k) if item in relevant_ids)
    return hits / float(len(relevant_ids))


def reciprocal_rank(
    retrieved_ids: Sequence[str],
    relevant_ids: AbstractSet[str],
) -> float:
    """Compute 1 / rank of the first relevant retrieved item, or ``0.0`` if none."""
    if not relevant_ids:
        return 0.0
    for rank, item in enumerate(retrieved_ids, start=1):
        if item in relevant_ids:
            return 1.0 / float(rank)
    return 0.0


def source_attribution_correctness(
    cited_ids: Sequence[str],
    retrieved_ids: AbstractSet[str],
    relevant_ids: AbstractSet[str] | None = None,
) -> float:
    """Fraction of unique cited IDs present in retrieved_ids (and relevant_ids).

    Returns ``1.0`` when no citations are made and ``relevant_ids`` is empty or
    unspecified; returns ``0.0`` when citations are expected (non-empty
    ``relevant_ids``) but ``cited_ids`` is empty.
    """
    unique_cited = list(dict.fromkeys(cid.strip() for cid in cited_ids if cid.strip()))
    if not unique_cited:
        return 0.0 if relevant_ids else 1.0

    valid_count = 0
    for cid in unique_cited:
        in_retrieved = cid in retrieved_ids
        in_relevant = True if relevant_ids is None else cid in relevant_ids
        if in_retrieved and in_relevant:
            valid_count += 1
    return valid_count / float(len(unique_cited))


def evaluate_retrieval(
    cases: Sequence[RetrievalEvalCase],
    *,
    k_values: Sequence[int] = (1, 3, 5),
) -> dict[str, Any]:
    """Aggregate retrieval metrics separating in-scope and no-result queries."""
    if not k_values or any(k < 1 for k in k_values):
        raise TriageValidationError("k_values must contain positive integers")
    ordered_k = tuple(sorted(set(k_values)))

    in_scope = [case for case in cases if not case.expect_no_result]
    no_result = [case for case in cases if case.expect_no_result]

    precision_by_k: dict[int, float] = {}
    recall_by_k: dict[int, float] = {}
    for k in ordered_k:
        if in_scope:
            precision_by_k[k] = sum(
                precision_at_k(c.retrieved_ids, c.relevant_ids, k) for c in in_scope
            ) / float(len(in_scope))
            recall_by_k[k] = sum(
                recall_at_k(c.retrieved_ids, c.relevant_ids, k) for c in in_scope
            ) / float(len(in_scope))
        else:
            precision_by_k[k] = 0.0
            recall_by_k[k] = 0.0

    mrr = (
        sum(reciprocal_rank(c.retrieved_ids, c.relevant_ids) for c in in_scope)
        / float(len(in_scope))
        if in_scope
        else 0.0
    )

    cited_cases = [c for c in in_scope if c.cited_ids]
    attribution_correctness = (
        sum(
            source_attribution_correctness(
                c.cited_ids, set(c.retrieved_ids), c.relevant_ids
            )
            for c in cited_cases
        )
        / float(len(cited_cases))
        if cited_cases
        else None
    )

    no_result_empty_count = sum(1 for c in no_result if not c.retrieved_ids)
    no_result_empty_rate = (
        no_result_empty_count / float(len(no_result)) if no_result else None
    )

    out_of_scope_report: list[dict[str, Any]] = []
    oos_top1_scores: list[float] = []
    for case in no_result:
        top1_score = case.retrieved_scores[0] if case.retrieved_scores else None
        if top1_score is not None:
            oos_top1_scores.append(top1_score)
        out_of_scope_report.append(
            {
                "query_id": case.query_id,
                "retrieved_count": len(case.retrieved_ids),
                "top1_id": case.retrieved_ids[0] if case.retrieved_ids else None,
                "top1_score": top1_score,
            }
        )

    in_scope_top1_scores = [
        case.retrieved_scores[0] for case in in_scope if case.retrieved_scores
    ]

    return {
        "n_total": len(cases),
        "n_in_scope": len(in_scope),
        "n_no_result": len(no_result),
        "k_values": list(ordered_k),
        "precision_at_k": precision_by_k,
        "recall_at_k": recall_by_k,
        "mrr": mrr,
        "source_attribution_correctness": attribution_correctness,
        "no_result_empty_count": no_result_empty_count,
        "no_result_empty_rate": no_result_empty_rate,
        "no_result_score_min": min(oos_top1_scores) if oos_top1_scores else None,
        "no_result_score_max": max(oos_top1_scores) if oos_top1_scores else None,
        "no_result_score_mean": (
            sum(oos_top1_scores) / float(len(oos_top1_scores))
            if oos_top1_scores
            else None
        ),
        "in_scope_score_min": (
            min(in_scope_top1_scores) if in_scope_top1_scores else None
        ),
        "in_scope_score_max": (
            max(in_scope_top1_scores) if in_scope_top1_scores else None
        ),
        "out_of_scope_report": out_of_scope_report,
    }


__all__ = [
    "RetrievalEvalCase",
    "evaluate_retrieval",
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "source_attribution_correctness",
]
