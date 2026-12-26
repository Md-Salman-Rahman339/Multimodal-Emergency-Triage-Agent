"""FAISS IndexFlatIP vector store with persisted chunk alignment and metadata.

Follows ``docs/11_RAG_IMPLEMENTATION.md`` section 7:
- Uses ``faiss.IndexFlatIP`` on L2-normalized float32 vectors (exact cosine search).
- Persists ``protocols.faiss``, ``chunk_ids.json``, ``chunks.json``, and
  ``meta.json`` in one directory with strict consistency checks on load.
- Handles empty indexes explicitly and fails loudly on dimension or metadata
  mismatches.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from numpy.typing import NDArray

from triage.core.exceptions import TriageValidationError
from triage.rag.chunker import ProtocolChunk
from triage.rag.embedder import l2_normalize

INDEX_FILENAME = "protocols.faiss"
CHUNK_IDS_FILENAME = "chunk_ids.json"
CHUNKS_FILENAME = "chunks.json"
META_FILENAME = "meta.json"


@dataclass(frozen=True)
class IndexMetadata:
    """Persisted metadata describing one built FAISS protocol index."""

    model_name: str
    dim: int
    count: int
    built_at: str
    corpus_checksum: str
    chunk_max_chars: int
    chunk_overlap_chars: int
    include_drafts: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "model_name": self.model_name,
            "dim": self.dim,
            "count": self.count,
            "built_at": self.built_at,
            "corpus_checksum": self.corpus_checksum,
            "chunk_max_chars": self.chunk_max_chars,
            "chunk_overlap_chars": self.chunk_overlap_chars,
            "include_drafts": self.include_drafts,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IndexMetadata:
        try:
            return cls(
                model_name=str(data["model_name"]).strip(),
                dim=int(data["dim"]),
                count=int(data["count"]),
                built_at=str(data["built_at"]).strip(),
                corpus_checksum=str(data["corpus_checksum"]).strip(),
                chunk_max_chars=int(data["chunk_max_chars"]),
                chunk_overlap_chars=int(data["chunk_overlap_chars"]),
                include_drafts=bool(data.get("include_drafts", False)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise TriageValidationError(f"Malformed index meta.json: {exc}") from exc

    @classmethod
    def create(
        cls,
        *,
        model_name: str,
        dim: int,
        count: int,
        corpus_checksum: str,
        chunk_max_chars: int,
        chunk_overlap_chars: int,
        include_drafts: bool = False,
    ) -> IndexMetadata:
        return cls(
            model_name=model_name,
            dim=dim,
            count=count,
            built_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            corpus_checksum=corpus_checksum,
            chunk_max_chars=chunk_max_chars,
            chunk_overlap_chars=chunk_overlap_chars,
            include_drafts=include_drafts,
        )


class FAISSStore:
    """Exact cosine-similarity store backed by ``faiss.IndexFlatIP``."""

    def __init__(
        self,
        dim: int,
        *,
        index: Any | None = None,
        chunk_ids: Sequence[str] | None = None,
        chunks_by_id: dict[str, ProtocolChunk] | None = None,
    ) -> None:
        if dim < 1:
            raise TriageValidationError("FAISS index dimension must be >= 1")
        self._dim = dim
        self._index: Any = index if index is not None else faiss.IndexFlatIP(dim)
        if int(self._index.d) != dim:
            raise TriageValidationError(
                f"FAISS index dimension {int(self._index.d)} does not match {dim}"
            )
        self._chunk_ids: list[str] = list(chunk_ids) if chunk_ids is not None else []
        self._chunks_by_id: dict[str, ProtocolChunk] = (
            dict(chunks_by_id) if chunks_by_id is not None else {}
        )
        if int(self._index.ntotal) != len(self._chunk_ids):
            raise TriageValidationError(
                "FAISS index vector count does not match chunk_ids length"
            )

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def count(self) -> int:
        return int(self._index.ntotal)

    @property
    def chunk_ids(self) -> tuple[str, ...]:
        return tuple(self._chunk_ids)

    def get_chunk(self, chunk_id: str) -> ProtocolChunk | None:
        return self._chunks_by_id.get(chunk_id)

    def add(
        self, chunks: Sequence[ProtocolChunk], vectors: NDArray[np.float32]
    ) -> None:
        """Add chunks and their L2-normalized embeddings to the FAISS index."""
        if not chunks:
            return
        arr = np.asarray(vectors, dtype=np.float32)
        if arr.ndim != 2:
            raise TriageValidationError(
                f"Expected 2D passage embeddings, got {arr.ndim}D"
            )
        if arr.shape[0] != len(chunks):
            raise TriageValidationError(
                f"Chunk count ({len(chunks)}) != vector count ({arr.shape[0]})"
            )
        if arr.shape[1] != self._dim:
            raise TriageValidationError(
                f"Embedding dim mismatch: expected {self._dim}, got {arr.shape[1]}"
            )
        seen_new: set[str] = set()
        for chunk in chunks:
            if chunk.chunk_id in self._chunks_by_id or chunk.chunk_id in seen_new:
                raise TriageValidationError(
                    f"Duplicate chunk_id in FAISS store: {chunk.chunk_id!r}"
                )
            seen_new.add(chunk.chunk_id)

        normalized = np.ascontiguousarray(l2_normalize(arr), dtype=np.float32)
        self._index.add(normalized)
        for chunk in chunks:
            self._chunk_ids.append(chunk.chunk_id)
            self._chunks_by_id[chunk.chunk_id] = chunk

    def search(
        self, query_vector: NDArray[np.float32], top_k: int
    ) -> list[tuple[str, float]]:
        """Return up to ``top_k`` ``(chunk_id, similarity)`` hits ordered cleanly."""
        if top_k < 1:
            raise TriageValidationError("top_k must be >= 1")
        vec = np.asarray(query_vector, dtype=np.float32)
        if vec.ndim != 1:
            raise TriageValidationError(f"Expected 1D query vector, got {vec.ndim}D")
        if vec.shape[0] != self._dim:
            raise TriageValidationError(
                f"Query dimension mismatch: expected {self._dim}, got {vec.shape[0]}"
            )
        if self.count == 0:
            return []

        query_norm = np.ascontiguousarray(
            l2_normalize(vec).reshape(1, self._dim), dtype=np.float32
        )
        effective_k = min(top_k, self.count)
        scores, indices = self._index.search(query_norm, effective_k)

        hits: list[tuple[str, float]] = []
        for raw_score, raw_idx in zip(scores[0], indices[0], strict=True):
            idx = int(raw_idx)
            if idx < 0 or idx >= len(self._chunk_ids):
                continue
            hits.append((self._chunk_ids[idx], float(raw_score)))

        # Deterministic tie-breaking by chunk_id on equal scores.
        hits.sort(key=lambda item: (-round(item[1], 7), item[0]))
        return hits

    def save(self, out_dir: Path, *, metadata: IndexMetadata) -> None:
        """Persist FAISS index, aligned chunk IDs, chunk metadata, and meta.json."""
        if metadata.dim != self._dim:
            raise TriageValidationError(
                f"Metadata dim ({metadata.dim}) does not match store dim ({self._dim})"
            )
        if metadata.count != self.count:
            raise TriageValidationError(
                f"Metadata count ({metadata.count}) != store count ({self.count})"
            )
        out_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(out_dir / INDEX_FILENAME))
        (out_dir / CHUNK_IDS_FILENAME).write_text(
            json.dumps(self._chunk_ids, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        ordered_chunks = [
            self._chunks_by_id[cid].to_dict()
            for cid in self._chunk_ids
            if cid in self._chunks_by_id
        ]
        (out_dir / CHUNKS_FILENAME).write_text(
            json.dumps(ordered_chunks, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (out_dir / META_FILENAME).write_text(
            json.dumps(metadata.to_dict(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    @classmethod
    def load(
        cls,
        index_dir: Path,
        *,
        expected_model_name: str | None = None,
        expected_dim: int | None = None,
    ) -> tuple[FAISSStore, IndexMetadata]:
        """Load persisted FAISS index and metadata with strict consistency checks."""
        index_path = index_dir / INDEX_FILENAME
        chunk_ids_path = index_dir / CHUNK_IDS_FILENAME
        chunks_path = index_dir / CHUNKS_FILENAME
        meta_path = index_dir / META_FILENAME

        for required in (index_path, chunk_ids_path, chunks_path, meta_path):
            if not required.is_file():
                raise FileNotFoundError(f"Missing required index file: {required}")

        try:
            meta_payload: Any = json.loads(meta_path.read_text(encoding="utf-8"))
            chunk_ids_payload: Any = json.loads(
                chunk_ids_path.read_text(encoding="utf-8")
            )
            chunks_payload: Any = json.loads(chunks_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise TriageValidationError(
                f"Failed reading index metadata: {exc}"
            ) from exc

        if not isinstance(meta_payload, dict):
            raise TriageValidationError("meta.json must be a JSON object")
        metadata = IndexMetadata.from_dict(meta_payload)

        if not isinstance(chunk_ids_payload, list) or not all(
            isinstance(item, str) and item.strip() for item in chunk_ids_payload
        ):
            raise TriageValidationError("chunk_ids.json must be a list of chunk IDs")
        chunk_ids = [item.strip() for item in chunk_ids_payload]

        if not isinstance(chunks_payload, list) or not all(
            isinstance(item, dict) for item in chunks_payload
        ):
            raise TriageValidationError("chunks.json must be a list of chunk objects")

        chunks_by_id: dict[str, ProtocolChunk] = {}
        for item in chunks_payload:
            chunk = ProtocolChunk.from_dict(item)
            chunks_by_id[chunk.chunk_id] = chunk

        index = faiss.read_index(str(index_path))
        if int(index.d) != metadata.dim:
            raise TriageValidationError(
                f"FAISS index dim ({int(index.d)}) != meta.json dim ({metadata.dim})"
            )
        if int(index.ntotal) != metadata.count or len(chunk_ids) != metadata.count:
            raise TriageValidationError(
                "FAISS index vector count, chunk_ids.json, and meta.json count disagree"
            )
        missing_meta = [cid for cid in chunk_ids if cid not in chunks_by_id]
        if missing_meta:
            raise TriageValidationError(
                f"chunks.json missing metadata for chunk_id(s): {missing_meta[:5]}"
            )
        if expected_dim is not None and metadata.dim != expected_dim:
            raise TriageValidationError(
                f"Index dimension ({metadata.dim}) != expected ({expected_dim})"
            )
        if (
            expected_model_name is not None
            and metadata.model_name != expected_model_name
        ):
            raise TriageValidationError(
                f"Index model ({metadata.model_name!r}) != expected "
                f"({expected_model_name!r})"
            )

        store = cls(
            metadata.dim,
            index=index,
            chunk_ids=chunk_ids,
            chunks_by_id=chunks_by_id,
        )
        return store, metadata


__all__ = [
    "CHUNKS_FILENAME",
    "CHUNK_IDS_FILENAME",
    "INDEX_FILENAME",
    "META_FILENAME",
    "FAISSStore",
    "IndexMetadata",
]
