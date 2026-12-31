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
from triage.llm.prompts import (
    ALLOWED_SYMPTOM_CODES,
    EXTRACTION_SYSTEM_PROMPT,
    UNTRUSTED_TEXT_END,
    UNTRUSTED_TEXT_START,
    build_extraction_user_prompt,
    sanitize_untrusted_text,
)
from triage.llm.provider_factory import (
    OpenAICompatibleLLMClient,
    create_llm_client,
)

__all__ = [
    "ALLOWED_SYMPTOM_CODES",
    "EXTRACTION_SYSTEM_PROMPT",
    "LLMClient",
    "LLMConfigurationError",
    "LLMError",
    "LLMProviderError",
    "LLMResponseError",
    "LLMTimeoutError",
    "OpenAICompatibleLLMClient",
    "TModel",
    "UNTRUSTED_TEXT_END",
    "UNTRUSTED_TEXT_START",
    "build_extraction_user_prompt",
    "create_llm_client",
    "sanitize_untrusted_text",
]
