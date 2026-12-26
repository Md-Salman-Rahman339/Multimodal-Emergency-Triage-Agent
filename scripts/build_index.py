"""Build a local FAISS protocol retrieval index from approved protocol documents.

Follows ``docs/11_RAG_IMPLEMENTATION.md`` section 7:
- Loads ``provenance.json`` and Markdown files from ``--corpus`` (only
  ``approval_status == "approved"`` by default; pass ``--include-drafts`` for
  offline development before supervisor approval).
- Chunks deterministically with heading hierarchy preserved.
- Embeds passages with ``intfloat/multilingual-e5-base`` (using ``passage: ``
  prefix) unless ``--use-fake-embedder`` is explicitly selected for offline tests.
- Writes ``protocols.faiss``, ``chunk_ids.json``, ``chunks.json``, and
  ``meta.json`` under ``--out`` (gitignored).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from triage.config.settings import Settings
from triage.core.exceptions import TriageError
from triage.rag.chunker import chunk_corpus, load_protocol_corpus
from triage.rag.embedder import E5Embedder, EmbedderProtocol, HashFakeEmbedder
from triage.rag.faiss_store import FAISSStore, IndexMetadata


def build_protocol_index(
    *,
    corpus_dir: Path,
    out_dir: Path,
    embedder: EmbedderProtocol,
    max_chars: int = 700,
    overlap_chars: int = 100,
    include_drafts: bool = False,
) -> IndexMetadata:
    """Build and persist a FAISS protocol index from ``corpus_dir`` to ``out_dir``."""
    documents, corpus_checksum = load_protocol_corpus(
        corpus_dir, include_drafts=include_drafts
    )
    if not documents:
        hint = (
            " (pass --include-drafts for dev indexing before approval)"
            if not include_drafts
            else ""
        )
        raise ValueError(f"No eligible protocol documents found in {corpus_dir}{hint}")

    chunks = chunk_corpus(documents, max_chars=max_chars, overlap_chars=overlap_chars)
    vectors = embedder.embed_passages([chunk.text for chunk in chunks])

    store = FAISSStore(embedder.dim)
    store.add(chunks, vectors)
    metadata = IndexMetadata.create(
        model_name=embedder.model_name,
        dim=embedder.dim,
        count=store.count,
        corpus_checksum=corpus_checksum,
        chunk_max_chars=max_chars,
        chunk_overlap_chars=overlap_chars,
        include_drafts=include_drafts,
    )
    store.save(out_dir, metadata=metadata)
    return metadata


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Build a local FAISS retrieval index from approved protocol Markdown docs."
        )
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        default=Path("data/protocols"),
        help="Directory containing protocol Markdown files and provenance.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/index"),
        help="Output directory for protocols.faiss and aligned metadata (gitignored)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Embedding model name (defaults to EMBEDDING_MODEL from settings)",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=700,
        help="Maximum characters per chunk (default: 700)",
    )
    parser.add_argument(
        "--overlap-chars",
        type=int,
        default=100,
        help="Word-aligned overlap characters between chunks (default: 100)",
    )
    parser.add_argument(
        "--include-drafts",
        action="store_true",
        help="Include draft protocol documents for local development testing",
    )
    parser.add_argument(
        "--use-fake-embedder",
        action="store_true",
        help="Use deterministic offline HashFakeEmbedder instead of E5 model weights",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    model_name = args.model or Settings().embedding_model
    embedder: EmbedderProtocol = (
        HashFakeEmbedder()
        if args.use_fake_embedder
        else E5Embedder(model_name=model_name)
    )
    try:
        metadata = build_protocol_index(
            corpus_dir=args.corpus,
            out_dir=args.out,
            embedder=embedder,
            max_chars=args.max_chars,
            overlap_chars=args.overlap_chars,
            include_drafts=args.include_drafts,
        )
    except (TriageError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"Built FAISS protocol index in {args.out}")
    print(f"  model: {metadata.model_name}")
    print(f"  dim: {metadata.dim}")
    print(f"  chunks: {metadata.count}")
    print(f"  corpus_checksum: {metadata.corpus_checksum}")
    print(f"  include_drafts: {metadata.include_drafts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
