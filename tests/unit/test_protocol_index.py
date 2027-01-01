"""Tests for default-runtime protocol index building and SQLite persistence."""

from __future__ import annotations

from pathlib import Path

from triage.rag.embedder import HashFakeEmbedder
from triage.rag.initializer import build_protocol_index, persist_protocol_index
from triage.storage.db import init_db
from triage.storage.repository import SQLiteProtocolRepository

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOLS_DIR = REPO_ROOT / "data" / "protocols"


def test_build_protocol_index_with_draft_fixtures_returns_sources() -> None:
    embedder = HashFakeEmbedder(dim=64)
    index = build_protocol_index(
        corpus_dir=PROTOCOLS_DIR,
        embedder=embedder,
        include_drafts=True,
    )
    assert len(index.documents) == 6
    assert len(index.chunks) > 0
    assert index.model_name == "hash-fake-e5"
    assert index.dim == 64
    results = index.retriever.retrieve(
        "chest pain cardiac care emergency evaluation",
        top_k=3,
    )
    assert len(results) == 3
    chunk_ids = {chunk.chunk_id for chunk in index.chunks}
    assert {result.chunk_id for result in results} <= chunk_ids
    assert all(result.title for result in results)
    assert all(result.source_name for result in results)


def test_build_protocol_index_approved_only_is_empty_without_fabrication() -> None:
    index = build_protocol_index(
        corpus_dir=PROTOCOLS_DIR,
        embedder=HashFakeEmbedder(dim=64),
        include_drafts=False,
    )
    assert index.documents == ()
    assert index.chunks == ()
    assert index.retriever.retrieve("chest pain", top_k=3) == []


def test_persist_protocol_index_is_idempotent_and_roundtrips(tmp_path: Path) -> None:
    db_path = tmp_path / "protocols.sqlite3"
    init_db(db_path)
    index = build_protocol_index(
        corpus_dir=PROTOCOLS_DIR,
        embedder=HashFakeEmbedder(dim=64),
        include_drafts=True,
    )
    persist_protocol_index(db_path, index)
    persist_protocol_index(db_path, index)

    repository = SQLiteProtocolRepository(db_path)
    documents = repository.list_documents()
    assert len(documents) == 6
    assert all(document.approval_status == "draft" for document in documents)
    first_chunk = index.chunks[0]
    stored_chunk = repository.get_chunk(first_chunk.chunk_id)
    assert stored_chunk is not None
    assert stored_chunk.doc_id == first_chunk.doc_id
    assert stored_chunk.text == first_chunk.text
    assert stored_chunk.metadata["title"] == first_chunk.title
    doc_chunks = repository.list_chunks(first_chunk.doc_id)
    assert doc_chunks
    assert all(chunk.doc_id == first_chunk.doc_id for chunk in doc_chunks)
