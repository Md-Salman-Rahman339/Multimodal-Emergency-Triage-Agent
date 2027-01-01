"""Lazy runtime providers for Streamlit pages.

The real application builds one :class:`HttpxTriageAPI` per browser session and
reuses it across reruns. Tests may inject a deterministic fake client through
``st.session_state["api_client"]`` without touching the network.
"""

from __future__ import annotations

from collections.abc import Callable, MutableMapping
from typing import Any, cast

from app.config import FrontendConfig, load_frontend_config
from app.utils.clients import TriageAPI, build_client_from_env

API_CLIENT_SESSION_KEY = "api_client"
_OWNED_CLIENT_SESSION_KEY = "_owned_api_client"


def get_frontend_config() -> FrontendConfig:
    """Return validated frontend configuration from the environment."""
    return load_frontend_config()


def resolve_api_client(
    state: MutableMapping[str, Any],
    *,
    factory: Callable[[], TriageAPI] = build_client_from_env,
) -> TriageAPI:
    """Return an injected or session-owned API client without touching secrets."""
    injected = state.get(API_CLIENT_SESSION_KEY)
    if injected is not None:
        return cast(TriageAPI, injected)
    owned = state.get(_OWNED_CLIENT_SESSION_KEY)
    if owned is None:
        owned = factory()
        state[_OWNED_CLIENT_SESSION_KEY] = owned
    return cast(TriageAPI, owned)


def get_api_client() -> TriageAPI:
    """Return the API client for the current Streamlit session."""
    import streamlit as st

    return resolve_api_client(st.session_state)


__all__ = [
    "API_CLIENT_SESSION_KEY",
    "get_api_client",
    "get_frontend_config",
    "resolve_api_client",
]
