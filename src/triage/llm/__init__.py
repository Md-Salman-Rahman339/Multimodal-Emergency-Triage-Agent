"""Provider-neutral LLM protocol, typed errors and adapters."""

from __future__ import annotations

from triage.llm.client import (
    LLMClient,
    LLMConfigurationError,
    LLMError,
    LLMProviderError,
    LLMResponseError,
    LLMTimeoutError,
    TModel,
)

__all__ = [
    "LLMClient",
    "LLMConfigurationError",
    "LLMError",
    "LLMProviderError",
    "LLMResponseError",
    "LLMTimeoutError",
    "TModel",
]
