"""Hand-calculated offline tests for M3-06 retrieval metrics and labelled queries."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from triage.core.exceptions import TriageValidationError
from triage.evaluation.retrieval_metrics import (
    RetrievalEvalCase,
    evaluate_retrieval,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
    source_attribution_correctness,
)
from triage.rag import (
    FAISSRetriever,
    FAISSStore,
    HashFakeEmbedder,
    chunk_corpus,
    load_protocol_corpus,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOLS_DIR = REPO_ROOT / "data" / "protocols"
QUERIES_PATH = PROTOCOLS_DIR / "retrieval_eval_queries.jsonl"


def test_precision_recall_and_mrr_hand_calculated() -> None:
    """Hand-calculated Precision@K, Recall@K, and MRR match exact fractions."""
    relevant = frozenset({"d2", "d4"})
    retrieved = ("d1", "d2", "d3", "d4", "d5")

    assert precision_at_k(retrieved, relevant, k=1) == pytest.approx(0.0)
    assert precision_at_k(retrieved, relevant, k=2) == pytest.approx(0.5)
    assert precision_at_k(retrieved, relevant, k=4) == pytest.approx(0.5)
    assert precision_at_k(retrieved, relevant, k=5) == pytest.approx(0.4)

    assert recall_at_k(retrieved, relevant, k=1) == pytest.approx(0.0)
    assert recall_at_k(retrieved, relevant, k=2) == pytest.approx(0.5)
    assert recall_at_k(retrieved, relevant, k=4) == pytest.approx(1.0)

    # First relevant item is at rank 2 -> RR = 1/2 = 0.5.
    assert reciprocal_rank(retrieved, relevant) == pytest.approx(0.5)
    assert reciprocal_rank(("d9", "d8"), relevant) == pytest.approx(0.0)


def test_retrieval_metrics_zero_division_and_validation() -> None:
    """Empty relevant sets and invalid k values behave safely."""
    assert recall_at_k(("d1", "d2"), frozenset(), k=2) == 0.0
    assert reciprocal_rank(("d1", "d2"), frozenset()) == 0.0
    assert precision_at_k((), frozenset({"d1"}), k=3) == 0.0

    with pytest.raises(TriageValidationError):
        precision_at_k(("d1",), frozenset({"d1"}), k=0)
    with pytest.raises(TriageValidationError):
        recall_at_k(("d1",), frozenset({"d1"}), k=0)


def test_source_attribution_correctness_hand_calculated() -> None:
    """Attribution checks existence in retrieved set and optional relevance."""
    retrieved = frozenset({"c1", "c2", "c3"})
    relevant = frozenset({"c1", "c2"})

    # 2 valid & relevant out of 3 cited (c4 is invented) -> 2/3.
    score = source_attribution_correctness(("c1", "c2", "c4"), retrieved, relevant)
    assert score == pytest.approx(2.0 / 3.0)

    # c3 is retrieved but not relevant -> 1/2 when relevant set supplied, 1.0 without.
    assert source_attribution_correctness(
        ("c1", "c3"), retrieved, relevant
    ) == pytest.approx(0.5)
    assert source_attribution_correctness(
        ("c1", "c3"), retrieved, None
    ) == pytest.approx(1.0)

    # Empty citations: 0.0 if relevant items expected, 1.0 if none expected.
    assert source_attribution_correctness((), retrieved, relevant) == 0.0
    assert source_attribution_correctness((), frozenset(), frozenset()) == 1.0


def test_evaluate_retrieval_separates_no_result_queries() -> None:
    """evaluate_retrieval reports in-scope metrics and separate out-of-scope scores."""
    cases = [
        RetrievalEvalCase(
            query_id="q1",
            relevant_ids=frozenset({"d1"}),
            retrieved_ids=("d1", "d2", "d3"),
            cited_ids=("d1",),
            retrieved_scores=(0.88, 0.72, 0.65),
        ),
        RetrievalEvalCase(
            query_id="q2",
            relevant_ids=frozenset({"d2", "d3"}),
            retrieved_ids=("d4", "d2", "d5"),
            cited_ids=("d2", "d99"),
            retrieved_scores=(0.81, 0.79, 0.60),
        ),
        RetrievalEvalCase(
            query_id="q3_oos",
            relevant_ids=frozenset(),
            retrieved_ids=(),
            expect_no_result=True,
            retrieved_scores=(),
        ),
        RetrievalEvalCase(
            query_id="q4_oos",
            relevant_ids=frozenset(),
            retrieved_ids=("d1",),
            expect_no_result=True,
            retrieved_scores=(0.76,),
        ),
    ]
    summary = evaluate_retrieval(cases, k_values=(1, 3))

    assert summary["n_total"] == 4
    assert summary["n_in_scope"] == 2
    assert summary["n_no_result"] == 2
    # P@1: (1.0 + 0.0) / 2 = 0.5; P@3: (1/3 + 1/3) / 2 = 1/3
    assert summary["precision_at_k"][1] == pytest.approx(0.5)
    assert summary["precision_at_k"][3] == pytest.approx(1.0 / 3.0)
    # R@1: (1.0 + 0.0) / 2 = 0.5; R@3: (1.0 + 0.5) / 2 = 0.75
    assert summary["recall_at_k"][1] == pytest.approx(0.5)
    assert summary["recall_at_k"][3] == pytest.approx(0.75)
    # MRR: (1.0 + 0.5) / 2 = 0.75
    assert summary["mrr"] == pytest.approx(0.75)
    # Attribution: (1.0 + 0.5) / 2 = 0.75
    assert summary["source_attribution_correctness"] == pytest.approx(0.75)
    # No-result: 1 of 2 returned empty -> 0.5; real OOS score reported separately.
    assert summary["no_result_empty_count"] == 1
    assert summary["no_result_empty_rate"] == pytest.approx(0.5)
    assert summary["no_result_score_min"] == pytest.approx(0.76)
    assert summary["no_result_score_max"] == pytest.approx(0.76)
    assert summary["no_result_score_mean"] == pytest.approx(0.76)
    assert summary["in_scope_score_min"] == pytest.approx(0.81)
    assert summary["in_scope_score_max"] == pytest.approx(0.88)
    assert summary["out_of_scope_report"] == [
        {
            "query_id": "q3_oos",
            "retrieved_count": 0,
            "top1_id": None,
            "top1_score": None,
        },
        {
            "query_id": "q4_oos",
            "retrieved_count": 1,
            "top1_id": "d1",
            "top1_score": 0.76,
        },
    ]


def test_labelled_retrieval_eval_queries_schema_and_provenance() -> None:
    """data/protocols/retrieval_eval_queries.jsonl has 30-60 valid labelled queries."""
    provenance = json.loads(
        (PROTOCOLS_DIR / "provenance.json").read_text(encoding="utf-8")
    )
    known_doc_ids = {doc["doc_id"] for doc in provenance["documents"]}

    records = [
        json.loads(line)
        for line in QUERIES_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert 30 <= len(records) <= 60
    seen_ids: set[str] = set()
    no_result_count = 0
    covered_docs: set[str] = set()

    for rec in records:
        qid = rec["query_id"]
        assert qid not in seen_ids
        seen_ids.add(qid)
        assert rec["synthetic"] is True
        assert rec["query"].strip()
        assert rec["language_variant"] in {"bangla", "banglish", "mixed"}
        assert rec["review_status"] == "pending_second_member_review"
        rel_docs = rec["relevant_doc_ids"]
        if rec["expect_no_result"]:
            no_result_count += 1
            assert rel_docs == []
        else:
            assert rel_docs
            assert set(rel_docs).issubset(known_doc_ids)
            covered_docs.update(rel_docs)

    assert no_result_count >= 3
    assert covered_docs == known_doc_ids


def test_dev_retrieval_evaluation_default_unfiltered_and_oos_score_report() -> None:
    """Default retrieval keeps relevant results and reports OOS scores separately."""
    docs, _ = load_protocol_corpus(PROTOCOLS_DIR, include_drafts=True)
    chunks = chunk_corpus(docs, max_chars=700, overlap_chars=100)
    embedder = HashFakeEmbedder(dim=128)
    store = FAISSStore(embedder.dim)
    store.add(chunks, embedder.embed_passages([c.text for c in chunks]))
    retriever = FAISSRetriever(embedder=embedder, store=store)

    records = [
        json.loads(line)
        for line in QUERIES_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    cases: list[RetrievalEvalCase] = []
    for rec in records:
        hits = retriever.retrieve(rec["query"], top_k=5)
        seen_docs: dict[str, float] = {}
        for hit in hits:
            if hit.doc_id not in seen_docs:
                seen_docs[hit.doc_id] = hit.similarity
        cases.append(
            RetrievalEvalCase(
                query_id=rec["query_id"],
                relevant_ids=frozenset(rec["relevant_doc_ids"]),
                retrieved_ids=tuple(seen_docs.keys()),
                expect_no_result=bool(rec["expect_no_result"]),
                retrieved_scores=tuple(seen_docs.values()),
            )
        )

    summary = evaluate_retrieval(cases, k_values=(1, 3, 5))
    assert summary["n_total"] == 36
    assert summary["n_in_scope"] == 32
    assert summary["n_no_result"] == 4
    # Default unfiltered retrieval does not drop relevant results.
    assert 0.60 <= summary["precision_at_k"][1] <= 1.0
    assert 0.60 <= summary["recall_at_k"][1] <= summary["recall_at_k"][3]
    assert summary["recall_at_k"][3] <= summary["recall_at_k"][5] <= 1.0
    assert 0.85 <= summary["recall_at_k"][5] <= 1.0
    assert 0.70 <= summary["mrr"] <= 1.0
    # Out-of-scope queries are reported separately with real scores.
    assert len(summary["out_of_scope_report"]) == 4
    assert summary["no_result_score_min"] is not None
    assert summary["no_result_score_max"] is not None
    assert (
        -1.0 <= summary["no_result_score_min"] <= summary["no_result_score_max"] <= 1.0
    )
    assert all(
        item["top1_score"] is not None for item in summary["out_of_scope_report"]
    )
