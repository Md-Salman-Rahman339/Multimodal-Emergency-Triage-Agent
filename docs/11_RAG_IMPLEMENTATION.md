# 11 - RAG and Knowledge Retrieval Guide

## 1. Objective

Given emergency context (fields and/or transcript), retrieve the most relevant
passages from the approved protocol corpus, with source metadata suitable for display
and evaluation. Owner: Member 3.

Current status: **Implemented and offline-tested (M3-01 to M3-06).** Modules
live in `src/triage/rag/` (`chunker.py`, `embedder.py`, `faiss_store.py`,
`retriever.py`), `scripts/build_index.py`, and
`src/triage/evaluation/retrieval_metrics.py`, verified by 17 offline tests
(`tests/unit/test_rag.py` and `tests/evaluation/test_retrieval_metrics.py`) using
`HashFakeEmbedder`. Protocol documents and dev query labels still require team /
supervisor human review.

## 2. RAG in Plain Terms

Retrieval-Augmented Generation has two stages:

1. **Retrieve:** convert the query and corpus chunks to vectors, find nearest chunks
   by cosine similarity, return top-K with metadata.
2. **Augment/Generate:** in the **product pipeline** (`TriageOrchestrator`),
   free-form LLM explanations are **deliberately disabled**; retrieved chunks are
   attached verbatim as structured `[doc_id#chunk_id]` citations inside the
   deterministic template (`compose_template_summary`). The optional LLM
   explanation path is isolated strictly to the offline academic Experiment 1
   harness (`src/triage/evaluation/rag_vs_llm_experiment.py`), whose real-model
   run is currently **NOT RUN**.

The retrieval stage is deterministic and independently testable; the generation
stage is probabilistic and constrained.

## 3. Corpus

- Source files: `data/protocols/*.md` plus `data/protocols/provenance.json`.
- Only `approval_status == "approved"` documents are loaded by default
  (`load_protocol_corpus(protocols_dir, include_drafts=False)`); development runs
  require explicit `include_drafts=True` (or `--include-drafts` in
  `scripts/build_index.py`).
- Each document records `doc_id`, `title`, `source_name`, `source_url`,
  `license_or_permission`, `approval_status`, and LF raw-byte SHA-256 `checksum`.
- Repository currently contains **6 synthetic draft Markdown documents** (34 chunks
  at default `max_chars=700`, `overlap_chars=100`), all with
  `approval_status="draft"` and `source_url=null`. **All 6 protocols still require
  team/supervisor human review and approval.**

## 4. Chunking (`rag/chunker.py`)

Goal: produce self-contained, retrievable passages with stable IDs.

Proposed algorithm:

1. Read markdown; preserve heading hierarchy in metadata (`section_path`).
2. Split on headings first, then by paragraphs/sentences until the character budget
   is reached.
3. Default budget: ~700 characters (proposal; tune on dev), overlap ~100 characters.
   Alternatively use token-based sizing (e.g. ~180 tokens with 30 overlap) if a
   tokenizer is available; record the choice.
4. Never split inside a word; prefer sentence boundaries (Bangla danda `।`, `.`, `!`,
   `?`).
5. Assign `chunk_id = f"{doc_id}::c{index:04d}"`; store `doc_id`, `chunk_index`,
   `text`, `token_count`/`char_count`, `section_path`, and stable order by
   `(doc_id, chunk_index)`.
6. Deduplicate empty/whitespace chunks; fail if a document yields zero chunks.

Determinism: chunking the same corpus with the same settings must produce identical
chunk IDs and text. A chunk manifest (`data/protocols/chunks.json` or DB table) is
written by the build script.

## 5. Embeddings (`rag/embedder.py`)

Model: `intfloat/multilingual-e5-base` (config `EMBEDDING_MODEL`).

Important usage rules for E5:

- Prefix queries with `"query: "` and passages with `"passage: "`.
- Apply the same prefix consistently at index time and query time.
- Output embeddings are L2-normalized; cosine similarity equals dot product.
- Truncate to model max length (512 tokens) — chunks must be sized accordingly.
- Cache the model per process; batch encode.

- Implemented classes:
  - `E5Embedder(model_name="intfloat/multilingual-e5-base", model=None)` with
    `"query: "` / `"passage: "` prefixes, L2 normalization, and batching.
  - `HashFakeEmbedder(dim=...)` for deterministic offline CI tests (no model
    download or network calls).
  - `cosine_similarity(a, b)` pure NumPy reference helper.

## 6. Cosine Similarity

For vectors `a`, `b`:

```text
cos(a, b) = (a · b) / (||a|| * ||b||)
```

With L2-normalized embeddings this equals `a · b`. Cosine is preferred over Euclidean
distance for text embeddings because it ignores vector magnitude and measures angle.
FAISS `IndexFlatIP` (inner product) on normalized vectors is therefore equivalent to
exact cosine search. `IndexFlatL2` would rank differently unless vectors are
normalized (then L2 ranking is monotonic with cosine).

Manual reference implementation for tests:

```python
def cosine(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    return 0.0 if denom == 0 else float(np.dot(a, b) / denom)
```

## 7. FAISS Store (`rag/faiss_store.py`)

- Index type: `IndexFlatIP` with `dim = embedder.dim`; add normalized passage
  vectors; search top-K returns `(scores, indices)` in descending score order.
- Keep an ordered `chunk_ids: list[str]` aligned by index position (row `i` is
  `chunk_ids[i]`). Persist alongside the index:
  - `data/index/protocols.faiss` (gitignored)
  - `data/index/chunk_ids.json` (or same in a tracked manifest with checksum)
  - `data/index/meta.json` (model name, dim, count, build time, corpus checksum)
- Implement `save(path)`, `load(path)`, `search(query_vec, k)`, with validation:
  - index dimension equals embedder dimension
  - `k <= ntotal`; handle empty index explicitly
  - mismatched metadata fails loudly
- Rebuild path: `scripts/build_index.py --corpus data/protocols --out data/index`
  reads approved docs, chunks, embeds, writes index + metadata.
- SQLite stores `protocol_documents`/`protocol_chunks` metadata; FAISS stores
  vectors. The chunk-id list is the join key.

## 8. Retriever (`rag/retriever.py`)

```python
class RetrievedChunk(BaseModel):
    chunk_id: str
    doc_id: str
    title: str
    source_name: str
    section_path: str | None
    text: str
    similarity: float
    rank: int


class Retriever(Protocol):
    def retrieve(self, query: str, top_k: int = 4) -> list[RetrievedChunk]: ...
```

- Implemented in `src/triage/rag/retriever.py` (`FAISSRetriever`,
  `build_retrieval_query`, `validate_citations`):
  - Validates `query.strip()` non-empty and `1 <= top_k <= 10`.
  - Embeds `"query: " + query`, searches `FAISSStore`, maps IDs to full
    `RetrievedChunk` metadata, and ranks deterministically.
  - Defaults to `min_similarity=None` (plain top-K cosine similarity);
    `min_similarity` is an optional parameter because a single cosine threshold
    does not reliably separate in-scope and out-of-scope queries on this small
    corpus (see §13).
  - Returns `[]` on an empty index; never fabricates citations.

## 9. Integration with the Agent

The agent calls `retrieve_protocols(query, top_k)` through `ToolRegistry`. The
returned `RetrievedChunk` objects are attached to `RecommendationDraft.sources` and
cited as `[doc_id#chunk_id]` inside the deterministic template summary
(`compose_template_summary`). Free-form LLM explanations are disabled in
`TriageOrchestrator`; `DeterministicSafetyValidator` (SR-07, SR-08, SR-10) verifies
that every cited chunk matches `retrieved_chunks` verbatim (including `text`) and
blocks if `retrieved_chunks` is missing. Retrieved text is always treated as
untrusted data (SR-09).

## 10. Retrieval Evaluation

Development query set: `data/protocols/retrieval_eval_queries.jsonl` (**36
synthetic dev queries**: 32 in-scope + 4 out-of-scope, all currently marked
`review_status="pending_second_member_review"`). Implemented in
`src/triage/evaluation/retrieval_metrics.py` (`precision_at_k`, `recall_at_k`,
`reciprocal_rank`, `source_attribution_correctness`, `evaluate_retrieval`).

- Out-of-scope queries are reported separately with their real similarity scores in
  `out_of_scope_report` (never merged into in-scope accuracy).
- Real `intfloat/multilingual-e5-base` retrieval benchmarks require local model
  weights and second-member review of labels; default CI tests run offline with
  `HashFakeEmbedder`.

## 11. RAG vs LLM-Only Comparison (M3-12 Harness)

Implemented in `src/triage/evaluation/rag_vs_llm_experiment.py` with **15 synthetic
dev-only tasks** (`data/protocols/rag_vs_llm_dev_tasks.jsonl`, `split="dev"`,
`review_status="pending_second_member_review"`).

- Condition A (`llm_only`, `sources=[]`) and Condition B (`rag_assisted`, top-K
  `FAISSRetriever` excerpts) receive identical tasks, `PatientFields`, and
  controlled tool outputs.
- **Real-model results are `NOT RUN`:** Member 2's `src/triage/llm/` provider
  adapter is still a placeholder and no `.env` API key is configured. The harness
  is verified offline with `FakeExperimentLLMClient` (`FAKE_DRY_RUN` only, never
  labelled as real) and enforces `used_real_model=True` rejection for fake/missing
  clients. Human rubric scores remain `pending_human_scoring`.

## 12. Testing Plan

| Test | Expected |
|---|---|
| Chunker deterministic on fixture markdown | identical chunks/IDs on rerun |
| Chunk size/overlap respected | no chunk empty; boundaries valid |
| Fake embedder + FAISS search | correct top-K order for known vectors |
| Cosine equals dot on normalized vectors | approximate equality |
| Save/load round trip | same search results |
| Dimension mismatch | explicit error |
| Empty index | returns `[]`, no crash |
| Retrieval returns metadata | doc/chunk/source fields populated |
| Citation validator rejects invented ID | blocked/flagged |
| No network in default tests | fake embedder; real model test marked slow |

## 13. Limitations and Future Work

- Small corpus means retrieval is easy; results do not generalize to large clinical
  libraries.
- Bangla retrieval quality depends on the embedding model's Bengali support; report
  per-language behaviour where possible.
- BM25 lexical retrieval and cross-encoder reranking are future enhancements, not
  implemented; do not claim them.
- Chunk boundaries can split context; heading-aware chunking reduces but does not
  eliminate this.
- Similarity scores are not calibrated relevance probabilities.
- **No-result threshold limitation:** A single cosine similarity threshold does not
  reliably separate in-scope queries from out-of-scope queries on this small corpus.
  - **Real `intfloat/multilingual-e5-base` score range:** **unmeasured** (attempted
    2026-12-27 via `E5Embedder("intfloat/multilingual-e5-base")` against the 36 dev
    queries in `data/protocols/retrieval_eval_queries.jsonl`; blocked offline with
    `LocalEntryNotFoundError` because model weights are not cached locally and no
    network access is available).
  - **Measured offline `HashFakeEmbedder(dim=128)` top-1 cosine scores** (2026-12-27,
    6 draft protocols / 34 chunks, 36 dev queries — offline fake-embedder scores,
    not E5 results): in-scope (n=32) `0.106–0.596`, out-of-scope (n=4) `0.173–0.226`,
    showing direct score overlap where a fixed threshold would drop relevant queries.
  - Accordingly, `FAISSRetriever` defaults to `min_similarity=None` (plain top-K
    cosine similarity without dropping relevant results), keeps `min_similarity` as
    an optional setting, returns `[]` on empty indexes, and reports out-of-scope
    queries separately with their real similarity scores in `evaluate_retrieval`.
