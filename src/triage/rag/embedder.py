"""Multilingual E5 embedding adapter, L2 normalization, and offline fake embedder.

Follows ``docs/11_RAG_IMPLEMENTATION.md`` sections 5 and 6:
- Default model is ``intfloat/multilingual-e5-base``.
- Queries are prefixed with ``"query: "`` and passages with ``"passage: "``.
- Output vectors are float32 and L2-normalized so inner product equals cosine
  similarity.
- External model loading is lazy, process-cached, and injectable so unit tests run
  completely offline without downloading weights.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from triage.core.exceptions import ServiceUnavailableError, TriageValidationError

DEFAULT_EMBEDDING_MODEL = "intfloat/multilingual-e5-base"
QUERY_PREFIX = "query: "
PASSAGE_PREFIX = "passage: "

_MODEL_CACHE: dict[tuple[str, str | None], Any] = {}
_TOKEN_RE = re.compile(r"[\w\u0980-\u09ff]+", re.UNICODE)


class EmbedderProtocol(Protocol):
    """Protocol implemented by real and offline-fake embedders."""

    @property
    def model_name(self) -> str:
        """Identifier of the embedding model."""
        ...

    @property
    def dim(self) -> int:
        """Output embedding dimensionality."""
        ...

    def embed_passages(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Embed passages with ``passage: `` prefix into shape ``(n, dim)`` float32."""
        ...

    def embed_query(self, text: str) -> NDArray[np.float32]:
        """Embed a query with ``query: `` prefix into shape ``(dim,)`` float32."""
        ...


def l2_normalize(vectors: NDArray[np.float32]) -> NDArray[np.float32]:
    """L2-normalize a 1D or 2D float32 array without dividing by zero."""
    arr = np.asarray(vectors, dtype=np.float32)
    if not np.all(np.isfinite(arr)):
        raise TriageValidationError("Embedding vectors must contain finite values only")
    if arr.ndim == 1:
        norm = float(np.linalg.norm(arr))
        if norm == 0.0:
            return np.zeros_like(arr, dtype=np.float32)
        return np.asarray(arr / norm, dtype=np.float32)
    if arr.ndim == 2:
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        safe_norms = np.where(norms == 0.0, 1.0, norms)
        normalized = np.where(norms == 0.0, 0.0, arr / safe_norms)
        return np.asarray(normalized, dtype=np.float32)
    raise TriageValidationError(f"Expected 1D or 2D array, got {arr.ndim}D")


def cosine_similarity(a: NDArray[np.float32], b: NDArray[np.float32]) -> float:
    """Compute exact cosine similarity between two 1D vectors."""
    vec_a = np.asarray(a, dtype=np.float32)
    vec_b = np.asarray(b, dtype=np.float32)
    if vec_a.ndim != 1 or vec_b.ndim != 1 or vec_a.shape != vec_b.shape:
        raise TriageValidationError("Cosine similarity requires equal-length 1D arrays")
    denom = float(np.linalg.norm(vec_a) * np.linalg.norm(vec_b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(vec_a, vec_b) / denom)


def _load_sentence_transformer(model_name: str, device: str | None) -> Any:
    cache_key = (model_name, device)
    cached = _MODEL_CACHE.get(cache_key)
    if cached is not None:
        return cached
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise ServiceUnavailableError(
            "sentence-transformers is required to load real embedding models"
        ) from exc
    kwargs: dict[str, Any] = {}
    if device is not None:
        kwargs["device"] = device
    model = SentenceTransformer(model_name, **kwargs)
    _MODEL_CACHE[cache_key] = model
    return model


class E5Embedder:
    """Embedding adapter for ``intfloat/multilingual-e5-base`` with E5 prefixes."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        *,
        model: Any | None = None,
        batch_size: int = 32,
        device: str | None = None,
    ) -> None:
        cleaned = model_name.strip()
        if not cleaned:
            raise TriageValidationError("model_name must not be empty")
        if batch_size < 1:
            raise TriageValidationError("batch_size must be at least 1")
        self._model_name = cleaned
        self._model = model
        self._batch_size = batch_size
        self._device = device
        self._dim: int | None = None

    @property
    def model_name(self) -> str:
        return self._model_name

    def _get_model(self) -> Any:
        if self._model is None:
            self._model = _load_sentence_transformer(self._model_name, self._device)
        return self._model

    @property
    def dim(self) -> int:
        if self._dim is None:
            model = self._get_model()
            getter = getattr(model, "get_sentence_embedding_dimension", None)
            if callable(getter):
                dim_val = getter()
                if isinstance(dim_val, int) and dim_val > 0:
                    self._dim = dim_val
                    return self._dim
            probe = self.embed_query("dimension probe")
            self._dim = int(probe.shape[0])
        return self._dim

    def _encode_prefixed(self, prefixed_texts: list[str]) -> NDArray[np.float32]:
        model = self._get_model()
        raw = model.encode(
            prefixed_texts,
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        arr = np.asarray(raw, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.ndim != 2 or arr.shape[0] != len(prefixed_texts) or arr.shape[1] < 1:
            raise TriageValidationError(
                f"Unexpected embedding output shape {arr.shape!r}"
            )
        self._dim = int(arr.shape[1])
        return l2_normalize(arr)

    def embed_passages(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Embed passages with ``passage: `` prefix into shape ``(n, dim)`` float32."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        prefixed: list[str] = []
        for text in texts:
            cleaned = text.strip()
            if not cleaned:
                raise TriageValidationError("Passage text must not be empty")
            prefixed.append(f"{PASSAGE_PREFIX}{cleaned}")
        return self._encode_prefixed(prefixed)

    def embed_query(self, text: str) -> NDArray[np.float32]:
        """Embed one query with ``query: `` prefix into shape ``(dim,)`` float32."""
        cleaned = text.strip()
        if not cleaned:
            raise TriageValidationError("Query text must not be empty")
        matrix = self._encode_prefixed([f"{QUERY_PREFIX}{cleaned}"])
        return np.asarray(matrix[0], dtype=np.float32)


class HashFakeEmbedder:
    """Deterministic offline embedder using hashed word/char n-grams for tests.

    Never confused with ``multilingual-e5-base``; its ``model_name`` defaults to
    ``"hash-fake-e5"``. Tracks ``last_prefixed_inputs`` for unit test assertions.
    """

    def __init__(self, *, dim: int = 128, model_name: str = "hash-fake-e5") -> None:
        if dim < 4:
            raise TriageValidationError("dim must be at least 4")
        self._dim = dim
        self._model_name = model_name
        self.last_prefixed_inputs: list[str] = []

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dim(self) -> int:
        return self._dim

    def _vectorize(self, content: str) -> NDArray[np.float32]:
        vec = np.zeros(self._dim, dtype=np.float32)
        tokens = _TOKEN_RE.findall(content.lower())
        features: list[str] = list(tokens)
        for token in tokens:
            if len(token) >= 3:
                for start in range(len(token) - 2):
                    features.append(f"3g:{token[start : start + 3]}")
        for feat in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self._dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[bucket] += sign
        return l2_normalize(vec)

    def embed_passages(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Embed passages deterministically while recording ``passage: `` prefixes."""
        if not texts:
            self.last_prefixed_inputs = []
            return np.zeros((0, self._dim), dtype=np.float32)
        prefixed: list[str] = []
        rows: list[NDArray[np.float32]] = []
        for text in texts:
            cleaned = text.strip()
            if not cleaned:
                raise TriageValidationError("Passage text must not be empty")
            prefixed.append(f"{PASSAGE_PREFIX}{cleaned}")
            rows.append(self._vectorize(cleaned))
        self.last_prefixed_inputs = prefixed
        return np.vstack(rows).astype(np.float32)

    def embed_query(self, text: str) -> NDArray[np.float32]:
        """Embed one query deterministically while recording ``query: `` prefix."""
        cleaned = text.strip()
        if not cleaned:
            raise TriageValidationError("Query text must not be empty")
        self.last_prefixed_inputs = [f"{QUERY_PREFIX}{cleaned}"]
        return self._vectorize(cleaned)


__all__ = [
    "DEFAULT_EMBEDDING_MODEL",
    "PASSAGE_PREFIX",
    "QUERY_PREFIX",
    "E5Embedder",
    "EmbedderProtocol",
    "HashFakeEmbedder",
    "cosine_similarity",
    "l2_normalize",
]
