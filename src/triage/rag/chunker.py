"""Heading-aware deterministic Markdown chunking and protocol corpus loader.

Follows ``docs/11_RAG_IMPLEMENTATION.md`` sections 3 and 4:
- Reads ``provenance.json`` and matching Markdown files from a protocol corpus.
- Indexes only ``approval_status == "approved"`` documents by default (opt-in
  ``include_drafts=True`` for development testing; ``rejected`` is never indexed).
- Preserves Markdown heading hierarchy in ``section_path``.
- Produces stable ``doc_id::cNNNN`` chunk IDs ordered by ``(doc_id, chunk_index)``.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from triage.core.exceptions import TriageValidationError

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[।.!?])\s+")
_SHA256_RE = re.compile(r"(?i)^(?:sha256:)?[0-9a-f]{64}$")


@dataclass(frozen=True)
class ProtocolDocument:
    """One loaded protocol document together with its provenance metadata."""

    doc_id: str
    title: str
    source_name: str
    source_url: str | None
    approval_status: str
    checksum: str
    text: str
    notes: str | None = None


@dataclass(frozen=True)
class ProtocolChunk:
    """One self-contained retrievable passage extracted from a protocol document."""

    chunk_id: str
    doc_id: str
    chunk_index: int
    title: str
    source_name: str
    section_path: str | None
    text: str
    char_count: int
    token_count: int

    def to_dict(self) -> dict[str, Any]:
        """Serialize chunk metadata and text to a JSON-compatible dictionary."""
        return {
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "chunk_index": self.chunk_index,
            "title": self.title,
            "source_name": self.source_name,
            "section_path": self.section_path,
            "text": self.text,
            "char_count": self.char_count,
            "token_count": self.token_count,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProtocolChunk:
        """Deserialize a chunk record from persisted JSON metadata."""
        return cls(
            chunk_id=str(data["chunk_id"]),
            doc_id=str(data["doc_id"]),
            chunk_index=int(data["chunk_index"]),
            title=str(data["title"]),
            source_name=str(data["source_name"]),
            section_path=(
                str(data["section_path"])
                if data.get("section_path") is not None
                else None
            ),
            text=str(data["text"]),
            char_count=int(data["char_count"]),
            token_count=int(data["token_count"]),
        )


def _extract_provenance_entries(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        if not all(isinstance(item, dict) for item in payload):
            raise TriageValidationError("Every provenance entry must be a JSON object")
        return [dict(item) for item in payload]
    if isinstance(payload, dict):
        if "doc_id" in payload:
            return [dict(payload)]
        documents = payload.get("documents")
        if isinstance(documents, list):
            if not all(isinstance(item, dict) for item in documents):
                raise TriageValidationError(
                    "Every document entry in provenance.json must be a JSON object"
                )
            return [dict(item) for item in documents]
        entries: list[dict[str, Any]] = []
        for key, value in payload.items():
            if not isinstance(value, dict):
                raise TriageValidationError(
                    f"Provenance entry '{key}' must be a JSON object"
                )
            entry = dict(value)
            entry.setdefault("doc_id", key)
            entries.append(entry)
        return entries
    raise TriageValidationError(
        "provenance.json must be a list, object, or documents wrapper"
    )


def load_protocol_corpus(
    corpus_dir: Path, *, include_drafts: bool = False
) -> tuple[list[ProtocolDocument], str]:
    """Load protocol documents with provenance and return ``(docs, corpus_checksum)``.

    Only ``approval_status == "approved"`` documents are loaded by default. Setting
    ``include_drafts=True`` also includes ``"draft"`` documents for offline
    development testing. ``"rejected"`` documents are never loaded.
    """
    provenance_path = corpus_dir / "provenance.json"
    if not provenance_path.is_file():
        raise TriageValidationError(f"Missing protocol provenance: {provenance_path}")
    try:
        payload: Any = json.loads(provenance_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TriageValidationError(f"Could not parse provenance.json: {exc}") from exc

    entries = _extract_provenance_entries(payload)
    allowed_statuses = {"approved", "draft"} if include_drafts else {"approved"}
    corpus_root = corpus_dir.resolve()

    loaded: list[tuple[ProtocolDocument, bytes]] = []
    seen_ids: set[str] = set()
    for entry in entries:
        doc_id = str(entry.get("doc_id", "")).strip()
        title = str(entry.get("title", "")).strip()
        source_name = str(entry.get("source_name", "")).strip()
        approval_status = str(entry.get("approval_status", "")).strip()
        checksum = str(entry.get("checksum", "")).strip()
        if not doc_id or not title or not source_name or not checksum:
            raise TriageValidationError(
                f"Incomplete provenance entry for doc_id={doc_id!r}"
            )
        if doc_id in seen_ids:
            raise TriageValidationError(f"Duplicate doc_id in provenance: {doc_id!r}")
        seen_ids.add(doc_id)

        if approval_status not in {"approved", "draft", "rejected"}:
            raise TriageValidationError(
                f"Invalid approval_status {approval_status!r} for {doc_id!r}"
            )
        if approval_status not in allowed_statuses:
            continue

        file_ref = entry.get("file", entry.get("filename"))
        filename = str(file_ref).strip() if file_ref is not None else f"{doc_id}.md"
        doc_path = (corpus_dir / filename).resolve()
        try:
            doc_path.relative_to(corpus_root)
        except ValueError as exc:
            raise TriageValidationError(
                f"Protocol path escapes corpus directory for {doc_id!r}"
            ) from exc
        if not doc_path.is_file():
            raise TriageValidationError(
                f"Protocol Markdown file not found for {doc_id!r}: {filename}"
            )

        raw_bytes = doc_path.read_bytes()
        if _SHA256_RE.fullmatch(checksum):
            expected_hex = checksum.lower().removeprefix("sha256:")
            actual_hex = hashlib.sha256(raw_bytes).hexdigest()
            if actual_hex != expected_hex:
                raise TriageValidationError(
                    f"Checksum mismatch for protocol document {doc_id!r}"
                )

        text = raw_bytes.decode("utf-8")
        if not text.strip():
            raise TriageValidationError(f"Protocol document {doc_id!r} is empty")

        raw_url = entry.get("source_url")
        source_url = (
            str(raw_url).strip()
            if isinstance(raw_url, str) and raw_url.strip()
            else None
        )
        raw_notes = entry.get("notes")
        notes = (
            str(raw_notes).strip()
            if isinstance(raw_notes, str) and raw_notes.strip()
            else None
        )
        loaded.append(
            (
                ProtocolDocument(
                    doc_id=doc_id,
                    title=title,
                    source_name=source_name,
                    source_url=source_url,
                    approval_status=approval_status,
                    checksum=checksum,
                    text=text,
                    notes=notes,
                ),
                raw_bytes,
            )
        )

    loaded.sort(key=lambda item: item[0].doc_id)
    hasher = hashlib.sha256()
    for doc, raw_bytes in loaded:
        hasher.update(doc.doc_id.encode("utf-8"))
        hasher.update(b"\x00")
        hasher.update(raw_bytes)
        hasher.update(b"\x00")
    corpus_checksum = f"sha256:{hasher.hexdigest()}"
    return [doc for doc, _ in loaded], corpus_checksum


def _split_markdown_sections(markdown_text: str) -> list[tuple[str | None, str]]:
    """Split Markdown into ``(section_path, body_text)`` blocks preserving headings."""
    heading_stack: list[tuple[int, str]] = []
    sections: list[tuple[str | None, str]] = []
    current_lines: list[str] = []

    def _flush() -> None:
        body = "\n".join(current_lines).strip()
        if body:
            path = " > ".join(title for _, title in heading_stack) or None
            sections.append((path, body))
        current_lines.clear()

    for line in markdown_text.replace("\r\n", "\n").split("\n"):
        match = _HEADING_RE.match(line)
        if match:
            _flush()
            level = len(match.group(1))
            heading_title = match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading_title))
        else:
            current_lines.append(line)
    _flush()
    return sections


def _split_into_units(text: str, max_chars: int) -> list[str]:
    """Split text by paragraphs, sentences (including Bangla danda), then words."""
    units: list[str] = []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text) if p.strip()]
    for paragraph in paragraphs:
        normalized_para = re.sub(r"\s+", " ", paragraph).strip()
        if len(normalized_para) <= max_chars:
            units.append(normalized_para)
            continue
        sentences = [
            s.strip() for s in _SENTENCE_SPLIT_RE.split(normalized_para) if s.strip()
        ]
        for sentence in sentences:
            if len(sentence) <= max_chars:
                units.append(sentence)
                continue
            words = sentence.split()
            current = ""
            for word in words:
                if not current:
                    current = word
                elif len(current) + 1 + len(word) <= max_chars:
                    current = f"{current} {word}"
                else:
                    units.append(current)
                    current = word
            if current:
                units.append(current)
    return units


def _overlap_tail(text: str, overlap_chars: int) -> str:
    """Take a trailing sequence of whole words up to ``overlap_chars`` characters.

    Never splits inside a word (including Bangla Unicode text). Returns ``""`` if
    ``overlap_chars <= 0`` or even the final whole word exceeds ``overlap_chars``.
    """
    if overlap_chars <= 0 or not text:
        return ""
    words = text.split()
    if not words:
        return ""
    selected: list[str] = []
    total_len = 0
    for word in reversed(words):
        added_len = len(word) if not selected else len(word) + 1
        if total_len + added_len > overlap_chars:
            break
        selected.append(word)
        total_len += added_len
    if not selected:
        return ""
    selected.reverse()
    return " ".join(selected)


def _pack_units(units: Sequence[str], max_chars: int, overlap_chars: int) -> list[str]:
    """Pack atomic text units into chunks obeying ``max_chars`` and word overlap."""
    chunks: list[str] = []
    current = ""
    for unit in units:
        if not current:
            current = unit
            continue
        candidate = f"{current} {unit}"
        if len(candidate) <= max_chars:
            current = candidate
            continue
        chunks.append(current)
        available_overlap = min(overlap_chars, max_chars - len(unit) - 1)
        overlap = _overlap_tail(current, available_overlap)
        if overlap:
            current = f"{overlap} {unit}"
        else:
            current = unit
    if current:
        chunks.append(current)
    return [chunk.strip() for chunk in chunks if chunk.strip()]


def chunk_document(
    document: ProtocolDocument,
    *,
    max_chars: int = 700,
    overlap_chars: int = 100,
) -> list[ProtocolChunk]:
    """Split one protocol document into deterministic heading-aware chunks."""
    if max_chars < 20:
        raise TriageValidationError("max_chars must be at least 20")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise TriageValidationError("overlap_chars must satisfy 0 <= overlap < max")
    if not document.text.strip():
        raise TriageValidationError(f"Document {document.doc_id!r} has empty text")

    sections = _split_markdown_sections(document.text)
    raw_chunks: list[tuple[str | None, str]] = []
    for section_path, body in sections:
        units = _split_into_units(body, max_chars)
        for chunk_text in _pack_units(units, max_chars, overlap_chars):
            raw_chunks.append((section_path, chunk_text))

    if not raw_chunks:
        raise TriageValidationError(
            f"Document {document.doc_id!r} yielded zero non-empty chunks"
        )

    result: list[ProtocolChunk] = []
    for index, (section_path, chunk_text) in enumerate(raw_chunks):
        result.append(
            ProtocolChunk(
                chunk_id=f"{document.doc_id}::c{index:04d}",
                doc_id=document.doc_id,
                chunk_index=index,
                title=document.title,
                source_name=document.source_name,
                section_path=section_path,
                text=chunk_text,
                char_count=len(chunk_text),
                token_count=len(chunk_text.split()),
            )
        )
    return result


def chunk_corpus(
    documents: Sequence[ProtocolDocument],
    *,
    max_chars: int = 700,
    overlap_chars: int = 100,
) -> list[ProtocolChunk]:
    """Chunk a corpus of protocol documents in stable (doc_id, chunk_index) order."""
    ordered_docs = sorted(documents, key=lambda doc: doc.doc_id)
    all_chunks: list[ProtocolChunk] = []
    for doc in ordered_docs:
        all_chunks.extend(
            chunk_document(doc, max_chars=max_chars, overlap_chars=overlap_chars)
        )
    return all_chunks


__all__ = [
    "ProtocolChunk",
    "ProtocolDocument",
    "chunk_corpus",
    "chunk_document",
    "load_protocol_corpus",
]
