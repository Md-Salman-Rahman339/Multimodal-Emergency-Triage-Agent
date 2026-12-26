# 11 - RAG and Knowledge Retrieval Guide

## 1. Objective

Given emergency context (fields and/or transcript), retrieve the most relevant
passages from the approved protocol corpus, with source metadata suitable for display
and evaluation. Owner: Member 3.

Current status: **Planned.** `src/triage/rag/` is a package placeholder;
`scripts/build_index.py` is a TODO stub. `sentence-transformers`, `faiss-cpu` and
`numpy` are declared dependencies.

## 2. RAG in Plain Terms

Retrieval-Augmented Generation has two stages:

1. **Retrieve:** convert the query and corpus chunks to vectors, find nearest chunks
   by cosine similarity, return top-K with metadata.
2. **Augment/Generate:** the agent passes retrieved excerpts as context to an LLM
   when composing an explanation, with citations. The model may summarize or explain
   but must not invent facts, resources, or routes; source ids must match retrieved
   chunks.

The retrieval stage is deterministic and independently testable; the generation
stage is probabilistic and constrained.

## 3. Corpus

- Source files: `data/protocols/*.md` plus `provenance.json`.
- Only `approval_status == "approved"` documents are indexed (proposal; configurable
  for dev testing with an explicit flag).
- Each document has `doc_id`, title, source name, source URL/permission, checksum.
- Repository currently contains only a placeholder README in `data/protocols/`.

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

```python
class Embedder:
    def __init__(self, model_name: str, model: Any | None = None) -> None: ...
    def embed_passages(
        self, texts: list[str]
    ) -> np.ndarray: ...  # shape (n, d), float32
    def embed_query(self, text: str) -> np.ndarray: ...  # shape (d,), float32
```

For tests, inject a fake embedder returning deterministic vectors (e.g. hashed
one-hot) so FAISS logic and retrieval ranking can be tested without downloading the
model.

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

Behaviour:

- Validate `query.strip()` non-empty and `top_k` in a bounded range (e.g. 1-10).
- Embed `"query: " + query`; search; map indices to chunk IDs; load chunk text from
  the metadata store; return ranked results.
- If index empty or no results: return `[]` and let the caller surface "no sources";
  never fabricate citations.
- Query construction for emergency context: join explicit fields into a short query
  such as `"chest_pain; adult; collapsed; difficulty breathing"` plus optional
  transcript snippet. Do not include PII (there is none in synthetic data).

## 9. Integration with the Agent

The agent calls `retrieve_protocols(query, top_k)` as a bounded tool. The returned
chunks are stored with the recommendation:

- `rank`, `similarity`, `doc_id`, `chunk_id`, `title`, `source_name`, snippet.
- When the LLM composes an explanation, it receives only these excerpts and must
  cite `[doc_id#chunk_id]`; the safety validator checks every cited ID exists in the
  retrieved set and that citations are not invented.
- Retrieved text is context, not instructions; prompt-injection text inside a
  protocol passage is treated as data.

## 10. Retrieval Evaluation

Use a labelled dev query set (proposal: 30-60 queries derived from synthetic
scenarios, each with relevant chunk IDs or relevant doc IDs determined by a
documented rule and human review).

Metrics:

- **Precision@K:** (# relevant retrieved in top K) / K.
- **Recall@K:** (# relevant retrieved in top K) / (# relevant total), when total
  relevant labels exist.
- **MRR (optional):** mean of 1/rank of first relevant result.
- **Source attribution correctness:** fraction of cited chunk IDs that exist and are
  relevant to the query.
- **No-result handling:** queries with no relevant corpus coverage should return
  empty or low scores and be reported separately (do not silently mark irrelevant
  chunks as correct).

Report K values used (e.g. K=1,3,5), embedding model, chunking configuration, and
corpus checksum. Because relevance labels are partly subjective, document the
labelling rubric and have a second member review a sample.

## 11. RAG vs LLM-Only Comparison (Design)

- Define 10-20 synthetic explanation tasks where grounded protocol context matters.
- Condition A: LLM-only (no retrieval).
- Condition B: retrieval-augmented with citations.
- Score with a documented rubric (e.g. factual support by retrieved sources,
  citation correctness, unsupported claim count, omission of disclaimers) and human
  review; report raw per-item judgements and agreement, not a invented accuracy.
- Keep both conditions on the same model, prompt budget and inputs where possible.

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
  Normalized `intfloat/multilingual-e5-base` vectors occupy a narrow cosine cone
  where out-of-scope queries can still score roughly `0.75-0.80`, whereas offline
  lexical fake embedders produce much lower scores (`~0.10-0.60`) where pure-Bangla
  in-scope queries overlap with out-of-scope noise. Accordingly, `FAISSRetriever`
  defaults to `min_similarity=None` (plain top-K cosine similarity without dropping
  relevant results), keeps `min_similarity` as an optional setting, returns `[]` on
  empty indexes, and reports out-of-scope queries separately with their real
  similarity scores in `evaluate_retrieval`.
