"""Protocol corpus indexing helpers for the default backend runtime."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from triage.rag.chunker import (
    ProtocolChunk,
    ProtocolDocument,
    chunk_corpus,
    load_protocol_corpus,
)
from triage.rag.embedder import EmbedderProtocol
from triage.rag.faiss_store import FAISSStore
from triage.rag.retriever import FAISSRetriever
from triage.storage.repository import (
    ProtocolChunkRecord,
    ProtocolDocumentRecord,
    SQLiteProtocolRepository,
)


@dataclass(frozen=True)
class ProtocolIndex:
    """In-memory protocol retrieval index with its source documents and chunks."""

    retriever: FAISSRetriever
    documents: tuple[ProtocolDocument, ...]
    chunks: tuple[ProtocolChunk, ...]
    model_name: str
    dim: int


def build_protocol_index(
    *,
    corpus_dir: Path,
    embedder: EmbedderProtocol,
    include_drafts: bool = True,
    max_chars: int = 700,
    overlap_chars: int = 100,
) -> ProtocolIndex:
    """Load, chunk and embed the synthetic protocol corpus into an in-memory index."""
    documents, _checksum = load_protocol_corpus(
        corpus_dir,
        include_drafts=include_drafts,
    )
    chunks = chunk_corpus(
        documents,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )
    store = FAISSStore(embedder.dim)
    if chunks:
        vectors = embedder.embed_passages([chunk.text for chunk in chunks])
        store.add(chunks, vectors)
    retriever = FAISSRetriever(embedder=embedder, store=store)
    return ProtocolIndex(
        retriever=retriever,
        documents=tuple(documents),
        chunks=tuple(chunks),
        model_name=embedder.model_name,
        dim=embedder.dim,
    )


def persist_protocol_index(
    db_path: str | Path,
    index: ProtocolIndex,
) -> None:
    """Upsert indexed protocol documents and chunks into SQLite metadata tables."""
    repository = SQLiteProtocolRepository(db_path)
    added_at = datetime.now(timezone.utc)
    for document in index.documents:
        repository.upsert_document(
            ProtocolDocumentRecord(
                doc_id=document.doc_id,
                title=document.title,
                source_name=document.source_name,
                source_url=document.source_url,
                approval_status=document.approval_status,
                checksum=document.checksum,
                added_at=added_at,
                notes=document.notes,
            )
        )
    chunks_by_doc: dict[str, list[ProtocolChunk]] = {}
    for chunk in index.chunks:
        chunks_by_doc.setdefault(chunk.doc_id, []).append(chunk)
    for doc_chunks in chunks_by_doc.values():
        for chunk in doc_chunks:
            repository.upsert_chunk(
                ProtocolChunkRecord(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    chunk_index=chunk.chunk_index,
                    text=chunk.text,
                    token_count=chunk.token_count,
                    metadata={
                        "title": chunk.title,
                        "source_name": chunk.source_name,
                        "section_path": chunk.section_path,
                        "char_count": chunk.char_count,
                    },
                )
            )


__all__ = [
    "ProtocolIndex",
    "build_protocol_index",
    "persist_protocol_index",
]
