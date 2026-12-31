"""Provider-neutral LLM client protocol.

Domain code depends only on ``LLMClient.complete_json`` and never on a vendor
SDK. Provider adapters implement this protocol and validate responses against
the requested Pydantic ``schema``.
"""

from __future__ import annotations

from typing import Protocol, TypeVar

from pydantic import BaseModel

TModel = TypeVar("TModel", bound=BaseModel)


class LLMClient(Protocol):
    """Provider-neutral structured JSON completion client."""

    def complete_json(
        self, *, system: str, user: str, schema: type[TModel]
    ) -> TModel:
        """Return a schema-validated model or raise an ``LLMError``."""
        ...


__all__ = ["LLMClient", "TModel"]
