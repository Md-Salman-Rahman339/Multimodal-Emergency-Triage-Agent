"""Protocol retriever returning ranked ``RetrievedChunk`` items with provenance.

Follows ``docs/11_RAG_IMPLEMENTATION.md`` sections 8 and 9 and
``docs/INTERFACE_AGREEMENT.md`` section 5.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from triage.core.enums import Breathing, Consciousness
from triage.core.exceptions import TriageValidationError
from triage.core.models import PatientFields, RetrievedChunk
from triage.rag.embedder import EmbedderProtocol
from triage.rag.faiss_store import FAISSStore


class Retriever(Protocol):
    """Protocol implemented by protocol retrieval adapters."""

    def retrieve(self, query: str, top_k: int = 4) -> list[RetrievedChunk]:
        """Retrieve up to ``top_k`` ranked protocol chunks with source metadata."""
        ...


def build_retrieval_query(
    fields: PatientFields,
    *,
    transcript_snippet: str | None = None,
    max_snippet_chars: int = 200,
) -> str:
    """Build a concise retrieval query from structured fields and optional snippet."""
    parts: list[str] = []
    if fields.reported_symptoms:
        parts.append(", ".join(fields.reported_symptoms))
    if fields.consciousness is not Consciousness.UNKNOWN:
        parts.append(f"consciousness {fields.consciousness.value}")
    if fields.breathing is not Breathing.UNKNOWN:
        parts.append(f"breathing {fields.breathing.value}")
    if fields.age_years is not None:
        parts.append(f"age {fields.age_years}")
    if transcript_snippet is not None:
        cleaned = " ".join(transcript_snippet.split())
        if cleaned:
            parts.append(cleaned[:max_snippet_chars])
    if not parts:
        return "general emergency intake workflow human review"
    return "; ".join(parts)


def validate_citations(
    cited_ids: Sequence[str],
    retrieved_chunks: Sequence[RetrievedChunk],
) -> tuple[list[str], list[str]]:
    """Verify every cited chunk ID exists in ``retrieved_chunks``.

    Returns ``(valid_ids, invented_ids)`` preserving input order without duplicates.
    """
    allowed = {chunk.chunk_id for chunk in retrieved_chunks}
    valid: list[str] = []
    invented: list[str] = []
    seen: set[str] = set()
    for raw_id in cited_ids:
        chunk_id = raw_id.strip()
        if not chunk_id or chunk_id in seen:
            continue
        seen.add(chunk_id)
        if chunk_id in allowed:
            valid.append(chunk_id)
        else:
            invented.append(chunk_id)
    return valid, invented


class FAISSRetriever:
    """FAISS-backed protocol retriever using an injected E5-compatible embedder."""

    def __init__(
        self,
        *,
        embedder: EmbedderProtocol,
        store: FAISSStore,
        min_similarity: float | None = None,
        max_top_k: int = 10,
    ) -> None:
        if max_top_k < 1:
            raise TriageValidationError("max_top_k must be >= 1")
        if min_similarity is not None and not math.isfinite(min_similarity):
            raise TriageValidationError("min_similarity must be finite or None")
        if embedder.dim != store.dim:
            raise TriageValidationError(
                f"Embedder dim ({embedder.dim}) does not match store dim ({store.dim})"
            )
        self._embedder = embedder
        self._store = store
        self._min_similarity = min_similarity
        self._max_top_k = max_top_k

    @classmethod
    def from_directory(
        cls,
        index_dir: Path,
        *,
        embedder: EmbedderProtocol,
        min_similarity: float | None = None,
        max_top_k: int = 10,
        validate_model_name: bool = True,
    ) -> FAISSRetriever:
        """Load a persisted FAISS index directory and bind it to ``embedder``."""
        store, _meta = FAISSStore.load(
            index_dir,
            expected_model_name=embedder.model_name if validate_model_name else None,
            expected_dim=embedder.dim,
        )
        return cls(
            embedder=embedder,
            store=store,
            min_similarity=min_similarity,
            max_top_k=max_top_k,
        )

    def retrieve(self, query: str, top_k: int = 4) -> list[RetrievedChunk]:
        """Embed ``query`` with E5 query prefix and return ranked ``RetrievedChunk``."""
        cleaned = query.strip()
        if not cleaned:
            raise TriageValidationError("Retrieval query must not be empty")
        if not 1 <= top_k <= self._max_top_k:
            raise TriageValidationError(
                f"top_k must be between 1 and {self._max_top_k}, got {top_k}"
            )
        if self._store.count == 0:
            return []

        query_vec = self._embedder.embed_query(cleaned)
        hits = self._store.search(query_vec, top_k=top_k)

        results: list[RetrievedChunk] = []
        rank = 0
        for chunk_id, similarity in hits:
            if self._min_similarity is not None and similarity < self._min_similarity:
                continue
            chunk = self._store.get_chunk(chunk_id)
            if chunk is None:
                continue
            rank += 1
            results.append(
                RetrievedChunk(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    title=chunk.title,
                    source_name=chunk.source_name,
                    section_path=chunk.section_path,
                    text=chunk.text,
                    similarity=similarity,
                    rank=rank,
                )
            )
        return results


__all__ = [
    "FAISSRetriever",
    "Retriever",
    "build_retrieval_query",
    "validate_citations",
]
