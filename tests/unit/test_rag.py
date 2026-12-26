"""Offline tests for M3-02..M3-05 RAG chunker, E5 embedder, FAISS store, retriever."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pytest

from triage.core.enums import Breathing, Consciousness
from triage.core.exceptions import TriageValidationError
from triage.core.models import PatientFields, RetrievedChunk
from triage.rag import (
    DEFAULT_EMBEDDING_MODEL,
    PASSAGE_PREFIX,
    QUERY_PREFIX,
    E5Embedder,
    FAISSRetriever,
    FAISSStore,
    HashFakeEmbedder,
    IndexMetadata,
    ProtocolChunk,
    ProtocolDocument,
    build_retrieval_query,
    chunk_corpus,
    chunk_document,
    cosine_similarity,
    l2_normalize,
    load_protocol_corpus,
    validate_citations,
)
from triage.rag.chunker import _overlap_tail

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOLS_DIR = REPO_ROOT / "data" / "protocols"


def _load_build_script() -> ModuleType:
    path = REPO_ROOT / "scripts" / "build_index.py"
    spec = importlib.util.spec_from_file_location("triage_build_index_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["triage_build_index_test"] = module
    spec.loader.exec_module(module)
    return module


class _SpySentenceModel:
    """Fake SentenceTransformer-shaped object recording exact prefixed inputs."""

    def __init__(self, dim: int = 8) -> None:
        self._dim = dim
        self.recorded_inputs: list[list[str]] = []

    def get_sentence_embedding_dimension(self) -> int:
        return self._dim

    def encode(
        self,
        texts: list[str],
        *,
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        convert_to_numpy: bool = True,
        show_progress_bar: bool = False,
    ) -> np.ndarray[Any, Any]:
        del batch_size, normalize_embeddings, convert_to_numpy, show_progress_bar
        self.recorded_inputs.append(list(texts))
        rows = []
        for idx, text in enumerate(texts):
            vec = np.zeros(self._dim, dtype=np.float32)
            vec[idx % self._dim] = 3.0
            vec[(len(text) + idx) % self._dim] += 4.0
            rows.append(vec)
        return np.vstack(rows)


def _sample_doc(
    doc_id: str = "sample_proto",
    text: str | None = None,
) -> ProtocolDocument:
    body = text or (
        "# Sample Emergency Reference\n\n"
        "## 1. Bangla Intake\n\n"
        "রোগী বুকে ব্যথা বললে অবস্থান যাচাই করুন। অজানা তথ্য অনুমান করবেন না। "
        "সব সুপারিশ মানব পর্যালোচনার জন্য অপেক্ষা করবে।\n\n"
        "### 1.1 Escalation\n\n"
        "Missing location or absent breathing always raises explicit safety flags. "
        "Deterministic services compute routes and eligibility without LLM guesses."
    )
    return ProtocolDocument(
        doc_id=doc_id,
        title="Sample Emergency Reference",
        source_name="Synthetic Test Draft",
        source_url=None,
        approval_status="approved",
        checksum="sha256:" + hashlib.sha256(body.encode("utf-8")).hexdigest(),
        text=body,
    )


def test_chunker_is_deterministic_preserves_headings_and_respects_budget() -> None:
    """Chunking produces identical IDs/text on rerun with valid bounds and headings."""
    doc = _sample_doc()
    first = chunk_document(doc, max_chars=120, overlap_chars=25)
    second = chunk_document(doc, max_chars=120, overlap_chars=25)

    assert first == second
    assert len(first) >= 3
    for idx, chunk in enumerate(first):
        assert chunk.chunk_id == f"sample_proto::c{idx:04d}"
        assert chunk.chunk_index == idx
        assert chunk.text.strip() != ""
        assert chunk.char_count == len(chunk.text)
        assert chunk.char_count <= 120
        assert chunk.token_count >= 1
    assert any(
        chunk.section_path == "Sample Emergency Reference > 1. Bangla Intake"
        for chunk in first
    )
    assert any(
        chunk.section_path
        == "Sample Emergency Reference > 1. Bangla Intake > 1.1 Escalation"
        for chunk in first
    )


def test_chunker_rejects_empty_doc_and_invalid_budget() -> None:
    """Empty text or invalid max_chars/overlap_chars fails loudly."""
    empty_doc = ProtocolDocument(
        doc_id="empty",
        title="Empty",
        source_name="Synthetic",
        source_url=None,
        approval_status="approved",
        checksum="none",
        text="   \n\n  ",
    )
    with pytest.raises(TriageValidationError):
        chunk_document(empty_doc)
    with pytest.raises(TriageValidationError):
        chunk_document(_sample_doc(), max_chars=10, overlap_chars=0)
    with pytest.raises(TriageValidationError):
        chunk_document(_sample_doc(), max_chars=100, overlap_chars=100)


def test_load_protocol_corpus_enforces_approval_status_and_checksum(
    tmp_path: Path,
) -> None:
    """Default skips drafts, include_drafts loads them, rejected never loads."""
    approved_md = "# Approved Doc\n\nApproved educational workflow note.\n"
    draft_md = "# Draft Doc\n\nDraft educational workflow note.\n"
    rejected_md = "# Rejected Doc\n\nRejected note must never load.\n"

    (tmp_path / "doc_a.md").write_bytes(approved_md.encode("utf-8"))
    (tmp_path / "doc_b.md").write_bytes(draft_md.encode("utf-8"))
    (tmp_path / "doc_c.md").write_bytes(rejected_md.encode("utf-8"))

    provenance = {
        "documents": [
            {
                "doc_id": "doc_b",
                "file": "doc_b.md",
                "title": "Draft Doc",
                "source_name": "Synthetic",
                "approval_status": "draft",
                "checksum": "sha256:"
                + hashlib.sha256(draft_md.encode("utf-8")).hexdigest(),
            },
            {
                "doc_id": "doc_a",
                "file": "doc_a.md",
                "title": "Approved Doc",
                "source_name": "Synthetic",
                "approval_status": "approved",
                "checksum": "sha256:"
                + hashlib.sha256(approved_md.encode("utf-8")).hexdigest(),
            },
            {
                "doc_id": "doc_c",
                "file": "doc_c.md",
                "title": "Rejected Doc",
                "source_name": "Synthetic",
                "approval_status": "rejected",
                "checksum": "sha256:"
                + hashlib.sha256(rejected_md.encode("utf-8")).hexdigest(),
            },
        ]
    }
    (tmp_path / "provenance.json").write_text(json.dumps(provenance), encoding="utf-8")

    approved_only, hash_a = load_protocol_corpus(tmp_path, include_drafts=False)
    assert [d.doc_id for d in approved_only] == ["doc_a"]
    assert hash_a.startswith("sha256:")

    with_drafts, hash_ab = load_protocol_corpus(tmp_path, include_drafts=True)
    assert [d.doc_id for d in with_drafts] == ["doc_a", "doc_b"]
    assert hash_ab != hash_a

    # Tampering with file content triggers checksum failure.
    (tmp_path / "doc_a.md").write_text("# Tampered\n", encoding="utf-8")
    with pytest.raises(TriageValidationError, match="Checksum mismatch"):
        load_protocol_corpus(tmp_path, include_drafts=False)


def test_e5_embedder_applies_query_and_passage_prefixes_and_normalizes() -> None:
    """E5Embedder prefixes queries/passages for e5-base and L2-normalizes vectors."""
    spy = _SpySentenceModel(dim=8)
    embedder = E5Embedder(model_name=DEFAULT_EMBEDDING_MODEL, model=spy)
    assert embedder.model_name == "intfloat/multilingual-e5-base"
    assert embedder.dim == 8

    passages = embedder.embed_passages(["বুকে ব্যথা প্রোটোকল", "chest pain workflow"])
    query = embedder.embed_query("বুকে ব্যথা")

    assert spy.recorded_inputs[0] == [
        f"{PASSAGE_PREFIX}বুকে ব্যথা প্রোটোকল",
        f"{PASSAGE_PREFIX}chest pain workflow",
    ]
    assert spy.recorded_inputs[1] == [f"{QUERY_PREFIX}বুকে ব্যথা"]
    assert passages.shape == (2, 8)
    assert query.shape == (8,)
    assert np.allclose(np.linalg.norm(passages, axis=1), 1.0, atol=1e-5)
    assert np.isclose(np.linalg.norm(query), 1.0, atol=1e-5)

    with pytest.raises(TriageValidationError):
        embedder.embed_query("   ")
    with pytest.raises(TriageValidationError):
        embedder.embed_passages(["valid", "  "])


def test_cosine_equals_dot_on_normalized_vectors_and_handles_zero_vector() -> None:
    """Cosine similarity matches dot product on L2-normalized vectors and handles 0."""
    a = l2_normalize(np.array([3.0, 4.0, 0.0], dtype=np.float32))
    b = l2_normalize(np.array([1.0, 2.0, 2.0], dtype=np.float32))
    zero = np.zeros(3, dtype=np.float32)

    assert np.isclose(cosine_similarity(a, b), float(np.dot(a, b)), atol=1e-6)
    assert np.isclose(cosine_similarity(a, b), 11.0 / 15.0, atol=1e-6)
    assert cosine_similarity(a, zero) == 0.0
    assert np.all(l2_normalize(zero) == 0.0)


def test_faiss_store_known_vectors_ranking_roundtrip_and_errors(tmp_path: Path) -> None:
    """FAISS IndexFlatIP ranks known vectors, round-trips, and validates dimensions."""
    chunks = [
        ProtocolChunk(
            chunk_id="doc_a::c0000",
            doc_id="doc_a",
            chunk_index=0,
            title="Doc A",
            source_name="Synthetic",
            section_path="Sec A",
            text="Chest pain intake checklist.",
            char_count=28,
            token_count=4,
        ),
        ProtocolChunk(
            chunk_id="doc_b::c0000",
            doc_id="doc_b",
            chunk_index=0,
            title="Doc B",
            source_name="Synthetic",
            section_path="Sec B",
            text="Burn unit referral checklist.",
            char_count=29,
            token_count=4,
        ),
        ProtocolChunk(
            chunk_id="doc_c::c0000",
            doc_id="doc_c",
            chunk_index=0,
            title="Doc C",
            source_name="Synthetic",
            section_path="Sec C",
            text="Road accident trauma workflow.",
            char_count=30,
            token_count=4,
        ),
    ]
    vectors = np.array(
        [
            [1.0, 0.0, 0.0, 0.0],
            [0.6, 0.8, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
        ],
        dtype=np.float32,
    )
    store = FAISSStore(dim=4)
    # Empty index returns [] without crashing.
    assert store.search(np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32), top_k=3) == []

    store.add(chunks, vectors)
    query = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)
    hits = store.search(query, top_k=10)  # k > ntotal handled cleanly
    assert [cid for cid, _ in hits] == ["doc_a::c0000", "doc_b::c0000", "doc_c::c0000"]
    assert np.isclose(hits[0][1], 1.0, atol=1e-5)
    assert np.isclose(hits[1][1], 0.6, atol=1e-5)
    assert np.isclose(hits[2][1], 0.0, atol=1e-5)

    # Dimension mismatch fails loudly.
    with pytest.raises(TriageValidationError, match="dimension mismatch"):
        store.search(np.array([1.0, 0.0], dtype=np.float32), top_k=1)

    # Save/load round trip yields identical results.
    meta = IndexMetadata.create(
        model_name="hash-fake-e5",
        dim=4,
        count=3,
        corpus_checksum="sha256:" + "0" * 64,
        chunk_max_chars=700,
        chunk_overlap_chars=100,
        include_drafts=True,
    )
    store.save(tmp_path / "idx", metadata=meta)
    reloaded, loaded_meta = FAISSStore.load(
        tmp_path / "idx", expected_model_name="hash-fake-e5", expected_dim=4
    )
    assert loaded_meta == meta
    assert reloaded.search(query, top_k=3) == hits

    # Mismatched expected dimension or model fails loudly on load.
    with pytest.raises(TriageValidationError, match="Index dimension"):
        FAISSStore.load(tmp_path / "idx", expected_dim=8)
    with pytest.raises(TriageValidationError, match="Index model"):
        FAISSStore.load(tmp_path / "idx", expected_model_name="other-model")


def test_faiss_retriever_returns_metadata_and_handles_no_result_and_citations() -> None:
    """Retriever fills RetrievedChunk metadata, handles no-result, checks citations."""
    docs, _ = load_protocol_corpus(PROTOCOLS_DIR, include_drafts=True)
    chunks = chunk_corpus(docs, max_chars=700, overlap_chars=100)
    embedder = HashFakeEmbedder(dim=128)
    vectors = embedder.embed_passages([c.text for c in chunks])

    store = FAISSStore(embedder.dim)
    store.add(chunks, vectors)
    retriever = FAISSRetriever(embedder=embedder, store=store, max_top_k=10)

    fields = PatientFields(
        reported_symptoms=["chest_pain"],
        consciousness=Consciousness.CONSCIOUS,
        breathing=Breathing.DIFFICULT,
    )
    query = build_retrieval_query(fields, transcript_snippet="বুকে ব্যথা হচ্ছে")
    assert "chest_pain" in query
    assert "বুকে ব্যথা" in query

    results = retriever.retrieve(query, top_k=4)
    assert len(results) == 4
    assert all(isinstance(item, RetrievedChunk) for item in results)
    assert [item.rank for item in results] == [1, 2, 3, 4]
    assert all(item.doc_id and item.title and item.source_name for item in results)
    assert any(item.doc_id == "chest_pain_reference" for item in results)

    # Citation validator rejects invented IDs.
    valid, invented = validate_citations(
        [results[0].chunk_id, "fake_doc::c9999"], results
    )
    assert valid == [results[0].chunk_id]
    assert invented == ["fake_doc::c9999"]

    # High threshold triggers a clean no-result path without fabricating citations.
    strict_retriever = FAISSRetriever(
        embedder=embedder, store=store, min_similarity=1.1
    )
    assert strict_retriever.retrieve("unrelated query", top_k=3) == []

    # Invalid top_k or empty query rejected.
    with pytest.raises(TriageValidationError):
        retriever.retrieve("   ", top_k=3)
    with pytest.raises(TriageValidationError):
        retriever.retrieve("chest pain", top_k=0)
    with pytest.raises(TriageValidationError):
        retriever.retrieve("chest pain", top_k=11)


def test_build_index_cli_offline_roundtrip_and_draft_guard(tmp_path: Path) -> None:
    """build_index.py refuses drafts by default and builds with --include-drafts."""
    build_mod = _load_build_script()
    out_dir = tmp_path / "index_out"

    # Repository data/protocols currently has only drafts -> default refuses cleanly.
    rc_default = build_mod.main(
        [
            "--corpus",
            str(PROTOCOLS_DIR),
            "--out",
            str(out_dir),
            "--use-fake-embedder",
        ]
    )
    assert rc_default == 1
    assert not out_dir.exists()

    # With --include-drafts and --use-fake-embedder, builds cleanly offline.
    rc_dev = build_mod.main(
        [
            "--corpus",
            str(PROTOCOLS_DIR),
            "--out",
            str(out_dir),
            "--include-drafts",
            "--use-fake-embedder",
        ]
    )
    assert rc_dev == 0

    embedder = HashFakeEmbedder(dim=128)
    retriever = FAISSRetriever.from_directory(out_dir, embedder=embedder)
    hits = retriever.retrieve("burn_unit আগুনে পুড়ে গেছে", top_k=3)
    assert hits
    assert any(hit.doc_id == "burn_reference" for hit in hits)


def test_chunk_overlap_preserves_whole_word_boundaries_in_bangla_and_english() -> None:
    """Overlap always starts and ends on whole words for Bangla and English text."""
    # Direct _overlap_tail checks including Bangla combining marks and long words.
    bangla_text = "রোগীর শ্বাসকষ্ট অজ্ঞান অবস্থা রক্তপাত হাসপাতাল নির্দেশিকা"
    tail = _overlap_tail(bangla_text, overlap_chars=22)
    assert tail == "হাসপাতাল নির্দেশিকা"
    assert len(tail) <= 22
    assert bangla_text.split()[-2:] == tail.split()

    # If overlap_chars is shorter than the last whole word, return "" (never slice).
    assert _overlap_tail("অ্যাম্বুলেন্স", overlap_chars=5) == ""
    assert _overlap_tail("electrocardiogram", overlap_chars=6) == ""

    # End-to-end chunk_document overlap check across multi-sentence Bangla + English.
    body = (
        "# বাংলা প্রোটোকল\n\n"
        "## ১. জরুরি নির্দেশিকা\n\n"
        "রোগী হঠাৎ বুকে ব্যথা ও শ্বাসকষ্টের কথা জানালে অবস্থান যাচাই করুন। "
        "কোনো অজানা বয়স বা চেতনার অবস্থা অনুমান করবেন না। "
        "সব অ্যাম্বুলেন্স এবং হাসপাতালের যোগ্যতা নির্ধারিত নিয়মে যাচাই হবে। "
        "প্রতিটি সুপারিশ মানব অপারেটরের অনুমোদনের জন্য অপেক্ষা করবে। "
        "Deterministic filters validate routes and eligibility with explicit reasons."
    )
    doc = _sample_doc(doc_id="bangla_overlap", text=body)
    chunks = chunk_document(doc, max_chars=110, overlap_chars=30)
    assert len(chunks) >= 3

    source_words = set(body.split())
    for chunk in chunks:
        chunk_words = chunk.text.split()
        assert chunk_words
        assert chunk_words[0] in source_words
        assert chunk_words[-1] in source_words
        assert chunk.char_count <= 110

    # Verify whole-word overlap between consecutive chunks in the same section.
    overlaps_found = 0
    for prev_chunk, next_chunk in zip(chunks, chunks[1:], strict=False):
        if prev_chunk.section_path != next_chunk.section_path:
            continue
        prev_words = prev_chunk.text.split()
        next_words = next_chunk.text.split()
        max_k = min(len(prev_words), len(next_words))
        matched_k = 0
        for k in range(max_k, 0, -1):
            if prev_words[-k:] == next_words[:k]:
                matched_k = k
                break
        if matched_k > 0:
            overlaps_found += 1
            overlap_str = " ".join(prev_words[-matched_k:])
            assert len(overlap_str) <= 30
    assert overlaps_found >= 1


def test_retriever_scores_match_plain_cosine_and_keep_relevant_results_by_default() -> (
    None
):
    """FAISSRetriever returns plain normalized cosine scores without dropping hits."""
    # Verify exact cosine calculation with E5Embedder + spy model (prefixes applied).
    spy = _SpySentenceModel(dim=8)
    e5 = E5Embedder(model_name=DEFAULT_EMBEDDING_MODEL, model=spy)
    sample_chunks = chunk_document(_sample_doc(), max_chars=200, overlap_chars=40)
    passage_vecs = e5.embed_passages([c.text for c in sample_chunks])
    e5_store = FAISSStore(e5.dim)
    e5_store.add(sample_chunks, passage_vecs)
    e5_retriever = FAISSRetriever(embedder=e5, store=e5_store)

    e5_hits = e5_retriever.retrieve("বুকে ব্যথা", top_k=len(sample_chunks))
    assert len(e5_hits) == len(sample_chunks)
    q_vec = e5.embed_query("বুকে ব্যথা")
    vec_by_id = {
        chunk.chunk_id: passage_vecs[idx] for idx, chunk in enumerate(sample_chunks)
    }
    for hit in e5_hits:
        expected_cos = cosine_similarity(q_vec, vec_by_id[hit.chunk_id])
        expected_dot = float(np.dot(q_vec, vec_by_id[hit.chunk_id]))
        assert hit.similarity == pytest.approx(expected_cos, abs=1e-5)
        assert hit.similarity == pytest.approx(expected_dot, abs=1e-5)

    # Default retriever (min_similarity=None) never drops relevant Bangla queries.
    docs, _ = load_protocol_corpus(PROTOCOLS_DIR, include_drafts=True)
    corpus_chunks = chunk_corpus(docs, max_chars=700, overlap_chars=100)
    fake_embedder = HashFakeEmbedder(dim=128)
    corpus_vecs = fake_embedder.embed_passages([c.text for c in corpus_chunks])
    corpus_store = FAISSStore(fake_embedder.dim)
    corpus_store.add(corpus_chunks, corpus_vecs)
    default_retriever = FAISSRetriever(embedder=fake_embedder, store=corpus_store)

    bangla_hits = default_retriever.retrieve("শ্বাসকষ্ট এবং অ্যাজমা, ভেন্টিলেটর সুবিধা", top_k=5)
    assert len(bangla_hits) == 5
    assert any(h.doc_id == "breathing_difficulty_reference" for h in bangla_hits)

    # Empty index returns [] by default.
    empty_store = FAISSStore(fake_embedder.dim)
    empty_retriever = FAISSRetriever(embedder=fake_embedder, store=empty_store)
    assert empty_retriever.retrieve("chest_pain", top_k=4) == []


def test_retriever_optional_min_similarity_filters_known_fake_vectors() -> None:
    """Optional min_similarity filters low hits while leaving default unfiltered."""

    class _KnownVectorFakeEmbedder:
        model_name = "known-vector-fake"
        dim = 4

        def embed_passages(self, texts: list[str]) -> np.ndarray[Any, Any]:
            del texts
            return np.array(
                [
                    [1.0, 0.0, 0.0, 0.0],
                    [0.6, 0.8, 0.0, 0.0],
                    [0.0, 0.0, 1.0, 0.0],
                ],
                dtype=np.float32,
            )

        def embed_query(self, text: str) -> np.ndarray[Any, Any]:
            if text == "orthogonal":
                return np.array([0.0, 0.0, 0.0, 1.0], dtype=np.float32)
            return np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32)

    chunks = [
        ProtocolChunk(
            chunk_id=f"doc_{idx}::c0000",
            doc_id=f"doc_{idx}",
            chunk_index=0,
            title=f"Doc {idx}",
            source_name="Synthetic",
            section_path="Section",
            text=f"Synthetic passage {idx}.",
            char_count=20,
            token_count=3,
        )
        for idx in range(3)
    ]
    embedder = _KnownVectorFakeEmbedder()
    store = FAISSStore(dim=4)
    store.add(chunks, embedder.embed_passages([c.text for c in chunks]))

    # Default (min_similarity=None) keeps all 3 hits with exact cosine scores.
    unfiltered = FAISSRetriever(embedder=embedder, store=store)
    all_hits = unfiltered.retrieve("aligned", top_k=3)
    assert [h.chunk_id for h in all_hits] == [
        "doc_0::c0000",
        "doc_1::c0000",
        "doc_2::c0000",
    ]
    assert [round(h.similarity, 4) for h in all_hits] == [1.0, 0.6, 0.0]

    # Explicit optional threshold keeps scores >= 0.5 and filters out 0.0.
    filtered = FAISSRetriever(embedder=embedder, store=store, min_similarity=0.5)
    kept = filtered.retrieve("aligned", top_k=3)
    assert [h.chunk_id for h in kept] == ["doc_0::c0000", "doc_1::c0000"]
    assert [h.rank for h in kept] == [1, 2]
    # Orthogonal query (all cosine scores == 0.0) returns [] when threshold > 0.
    assert filtered.retrieve("orthogonal", top_k=3) == []
