"""Provider factory and HTTPX OpenAI-compatible LLM adapter.

The adapter isolates provider-specific HTTP/JSON details from NLP code. API keys are
read from ``Settings`` (``SecretStr``/environment) and are never included in error
messages or logs. All unit tests use ``httpx.MockTransport`` or fake clients.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, SecretStr
from pydantic import ValidationError as PydanticValidationError

from triage.config.settings import Settings
from triage.llm.client import (
    LLMClient,
    LLMConfigurationError,
    LLMProviderError,
    LLMResponseError,
    LLMTimeoutError,
)

TModel = TypeVar("TModel", bound=BaseModel)

_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset(
    {408, 409, 425, 429, 500, 502, 503, 504}
)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _api_key_value(api_key: str | SecretStr | None) -> str:
    if api_key is None:
        return ""
    if isinstance(api_key, SecretStr):
        return api_key.get_secret_value().strip()
    return api_key.strip()


def _strip_code_fence(content: str) -> str:
    cleaned = content.strip()
    if cleaned.startswith("```") and cleaned.endswith("```"):
        cleaned = _FENCE_RE.sub("", cleaned).strip()
    return cleaned


class OpenAICompatibleLLMClient:
    """HTTPX adapter for OpenAI-compatible ``/chat/completions`` JSON responses."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        api_key: str | SecretStr | None,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        client: httpx.Client | None = None,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] | None = None,
    ) -> None:
        cleaned_base = base_url.strip().rstrip("/")
        cleaned_model = model.strip()
        key = _api_key_value(api_key)
        if not cleaned_base or not cleaned_model or not key:
            raise LLMConfigurationError(
                "LLM base URL, model and API key must all be configured."
            )
        if timeout_seconds <= 0:
            raise LLMConfigurationError("LLM timeout must be greater than zero.")
        if max_retries < 0:
            raise LLMConfigurationError("LLM max retries must be zero or greater.")
        self._base_url = cleaned_base
        self._model = cleaned_model
        self._api_key = key
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._sleep = sleep or time.sleep
        if client is not None:
            self._client = client
        else:
            self._client = httpx.Client(
                base_url=cleaned_base,
                timeout=httpx.Timeout(timeout_seconds),
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                },
                transport=transport,
            )

    def close(self) -> None:
        """Close the underlying HTTPX client."""
        self._client.close()

    def __enter__(self) -> OpenAICompatibleLLMClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _parse_response(self, response: httpx.Response, schema: type[TModel]) -> TModel:
        try:
            payload: Any = response.json()
        except ValueError as exc:
            raise LLMResponseError("LLM response was not valid JSON.") from exc
        if not isinstance(payload, dict):
            raise LLMResponseError("LLM response must be a JSON object.")
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMResponseError("LLM response did not contain choices.")
        first = choices[0]
        if not isinstance(first, dict):
            raise LLMResponseError("LLM response choice had an invalid format.")
        message = first.get("message")
        if not isinstance(message, dict):
            raise LLMResponseError("LLM response message had an invalid format.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise LLMResponseError("LLM response content was empty.")
        cleaned = _strip_code_fence(content)
        try:
            parsed: Any = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMResponseError("LLM response content was not valid JSON.") from exc
        if not isinstance(parsed, dict):
            raise LLMResponseError("LLM response JSON must be an object.")
        try:
            return schema.model_validate(parsed)
        except PydanticValidationError as exc:
            field_names = sorted(
                {str(error["loc"][0]) for error in exc.errors() if error["loc"]}
            )
            detail = f" ({', '.join(field_names)})" if field_names else ""
            raise LLMResponseError(
                f"LLM response failed schema validation{detail}."
            ) from exc

    def complete_json(
        self, *, system: str, user: str, schema: type[TModel]
    ) -> TModel:
        """Request a JSON object from the provider and validate it strictly."""
        body: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        }
        last_transport_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.post(
                    f"{self._base_url}/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                )
            except httpx.TimeoutException as exc:
                last_transport_error = exc
                if attempt < self._max_retries:
                    self._sleep(min(2.0, 0.25 * (2**attempt)))
                    continue
                raise LLMTimeoutError("LLM request timed out.") from exc
            except httpx.HTTPError as exc:
                last_transport_error = exc
                if attempt < self._max_retries:
                    self._sleep(min(2.0, 0.25 * (2**attempt)))
                    continue
                raise LLMProviderError(
                    "LLM provider could not be reached."
                ) from exc

            if response.status_code >= 400:
                if (
                    response.status_code in _RETRYABLE_STATUS_CODES
                    and attempt < self._max_retries
                ):
                    self._sleep(min(2.0, 0.25 * (2**attempt)))
                    continue
                raise LLMProviderError(
                    f"LLM provider returned HTTP {response.status_code}."
                )
            return self._parse_response(response, schema)
        raise LLMProviderError(
            "LLM request failed after retries."
        ) from last_transport_error


def create_llm_client(
    settings: Settings, *, transport: httpx.BaseTransport | None = None
) -> LLMClient:
    """Create the configured provider adapter from validated settings.

    The HTTPX adapter targets OpenAI-compatible ``/chat/completions`` endpoints;
    any provider name is accepted as long as model, API key and base URL are
    configured (the default placeholder values are rejected).
    """
    provider = settings.llm_provider.strip().lower()
    if not provider or provider in {"replace-me", "provider-neutral"}:
        raise LLMConfigurationError(
            "LLM_PROVIDER is not configured (still a placeholder)."
        )
    model = settings.llm_model.strip()
    if not model or model.lower() == "replace-me":
        raise LLMConfigurationError(
            "LLM_MODEL is not configured (still a placeholder)."
        )
    key = _api_key_value(settings.llm_api_key)
    if not key or key.lower() == "replace-me":
        raise LLMConfigurationError(
            "LLM_API_KEY is missing or still a placeholder."
        )
    return OpenAICompatibleLLMClient(
        base_url=settings.llm_base_url,
        model=model,
        api_key=key,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
        transport=transport,
    )


LLMProviderClient = OpenAICompatibleLLMClient

__all__ = [
    "LLMProviderClient",
    "OpenAICompatibleLLMClient",
    "create_llm_client",
]
