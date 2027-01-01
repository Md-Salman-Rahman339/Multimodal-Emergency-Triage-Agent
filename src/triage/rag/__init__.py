"""Protocol retrieval, chunking, multilingual-e5 embeddings, and FAISS store."""

from __future__ import annotations

from triage.rag.chunker import (
    ProtocolChunk,
    ProtocolDocument,
    chunk_corpus,
    chunk_document,
    load_protocol_corpus,
)
from triage.rag.embedder import (
    DEFAULT_EMBEDDING_MODEL,
    PASSAGE_PREFIX,
    QUERY_PREFIX,
    E5Embedder,
    EmbedderProtocol,
    HashFakeEmbedder,
    cosine_similarity,
    l2_normalize,
)
from triage.rag.faiss_store import (
    CHUNK_IDS_FILENAME,
    CHUNKS_FILENAME,
    INDEX_FILENAME,
    META_FILENAME,
    FAISSStore,
    IndexMetadata,
)
from triage.rag.initializer import (
    ProtocolIndex,
    build_protocol_index,
    persist_protocol_index,
)
from triage.rag.retriever import (
    FAISSRetriever,
    Retriever,
    build_retrieval_query,
    validate_citations,
)

__all__ = [
    "CHUNKS_FILENAME",
    "CHUNK_IDS_FILENAME",
    "DEFAULT_EMBEDDING_MODEL",
    "INDEX_FILENAME",
    "META_FILENAME",
    "PASSAGE_PREFIX",
    "QUERY_PREFIX",
    "E5Embedder",
    "EmbedderProtocol",
    "FAISSRetriever",
    "FAISSStore",
    "HashFakeEmbedder",
    "IndexMetadata",
    "ProtocolChunk",
    "ProtocolDocument",
    "ProtocolIndex",
    "Retriever",
    "build_protocol_index",
    "build_retrieval_query",
    "chunk_corpus",
    "chunk_document",
    "cosine_similarity",
    "l2_normalize",
    "load_protocol_corpus",
    "persist_protocol_index",
    "validate_citations",
]
