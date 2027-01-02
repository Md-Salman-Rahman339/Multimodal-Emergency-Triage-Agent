"""Safe API error rendering, page headers and shared page states."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import streamlit as st

from app.utils.clients import APIError


def format_api_error(error: APIError) -> str:
    """Build a display-safe error string including correlation ID and details."""
    status_part = (
        f" [{error.status_code} {error.code}]"
        if error.status_code
        else (f" [{error.code}]")
    )
    lines = [f"Backend request failed{status_part}: {error.message}"]
    if error.details:
        details = "; ".join(
            f"{item.get('field', 'request')}: {item.get('reason', 'invalid value')}"
            for item in error.details
        )
        lines.append(f"Details: {details}")
    if error.correlation_id:
        lines.append(f"Correlation ID: {error.correlation_id}")
    return "\n\n".join(lines)


def render_api_error(error: APIError, *, retry_hint: bool = True) -> None:
    """Render a safe API error banner without leaking raw backend details."""
    st.error(format_api_error(error))
    if retry_hint and error.is_unreachable:
        st.info(
            "The backend API could not be reached. Start or restart the FastAPI "
            "service, then retry this action."
        )


def render_page_header(title: str, subtitle: str | None = None) -> None:
    """Render a consistent page title and optional explanatory caption."""
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def render_empty_state(title: str, message: str) -> None:
    """Render an informative empty state without inventing data."""
    st.info(f"**{title}**\n\n{message}")


def render_read_only_notice(status_text: str) -> None:
    """Explain that a terminal case does not accept further edits or reviews."""
    st.info(
        f"Read-only case: status is {status_text}. Terminal cases cannot be "
        "edited, recomputed, approved, or rejected."
    )


@contextmanager
def loading_state(message: str = "Calling the backend API...") -> Iterator[None]:
    """Show a spinner while an API call is in progress."""
    with st.spinner(message):
        yield


__all__ = [
    "format_api_error",
    "loading_state",
    "render_api_error",
    "render_empty_state",
    "render_page_header",
    "render_read_only_notice",
]
