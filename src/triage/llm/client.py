"""Provider-neutral LLM client protocol and typed errors.

Domain code depends only on ``LLMClient.complete_json`` and never on a vendor
SDK. Provider adapters implement this protocol and validate responses against
the requested Pydantic ``schema``.
"""

from __future__ import annotations

from typing import Protocol, TypeVar

from pydantic import BaseModel

from triage.core.exceptions import TriageError

TModel = TypeVar("TModel", bound=BaseModel)


class LLMError(TriageError):
    """Base typed error for LLM configuration, transport and response failures."""

    code = "llm_error"
    default_message = "LLM request failed."


class LLMConfigurationError(LLMError):
    """Provider/model/credential configuration is missing or invalid."""

    code = "llm_configuration_error"
    default_message = "LLM configuration is incomplete or invalid."


class LLMTimeoutError(LLMError):
    """The provider did not respond within the configured timeout."""

    code = "llm_timeout"
    default_message = "LLM request timed out."


class LLMProviderError(LLMError):
    """The provider returned an HTTP or protocol-level error."""

    code = "llm_provider_error"
    default_message = "LLM provider returned an error."


class LLMResponseError(LLMError):
    """The provider response was not valid JSON or failed schema validation."""

    code = "llm_response_error"
    default_message = "LLM response could not be validated."


class LLMClient(Protocol):
    """Provider-neutral structured JSON completion client."""

    def complete_json(
        self, *, system: str, user: str, schema: type[TModel]
    ) -> TModel:
        """Return a schema-validated model or raise an ``LLMError``."""
        ...


__all__ = [
    "LLMClient",
    "LLMConfigurationError",
    "LLMError",
    "LLMProviderError",
    "LLMResponseError",
    "LLMTimeoutError",
    "TModel",
]
