"""Provider-neutral LLM protocol, typed errors, prompts and adapters."""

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
from triage.llm.provider_factory import (
    OpenAICompatibleLLMClient,
    create_llm_client,
)

__all__ = [
    "LLMClient",
    "LLMConfigurationError",
    "LLMError",
    "LLMProviderError",
    "LLMResponseError",
    "LLMTimeoutError",
    "OpenAICompatibleLLMClient",
    "TModel",
    "create_llm_client",
]
