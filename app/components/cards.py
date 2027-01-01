"""Metric cards, status displays and compact key/value components."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import streamlit as st

from app.utils.constants import CASE_STATUS_LABELS, status_label
from app.utils.formatting import (
    UNKNOWN_LABEL,
    display_unknown,
    format_case_status,
    format_flags,
    format_missing_fields,
)


def render_metric_card(
    label: str,
    value: Any,
    *,
    help_text: str | None = None,
) -> None:
    """Render one metric card with explicit unknown handling."""
    st.metric(
        label=label,
        value=display_unknown(value, unknown_label=UNKNOWN_LABEL),
        help=help_text,
    )


def render_metric_row(items: Sequence[tuple[str, Any, str | None]]) -> None:
    """Render a row of metric cards ``(label, value, help_text)``."""
    if not items:
        return
    columns = st.columns(len(items))
    for column, (label, value, help_text) in zip(columns, items, strict=True):
        with column:
            render_metric_card(label, value, help_text=help_text)


def render_status_badge(label: str, status: Any) -> None:
    """Render a textual status badge (never colour-only)."""
    st.markdown(f"**{label}:** {format_case_status(status)}")


def render_key_value(label: str, value: Any) -> None:
    """Render one labelled value, showing ``Unknown`` for absent values."""
    st.markdown(f"**{label}:** {display_unknown(value)}")


def render_flags(flags: Sequence[str] | None) -> None:
    """Render backend flags visibly, or a neutral caption when there are none."""
    if flags:
        st.warning(f"Flags: {format_flags(list(flags))}")
    else:
        st.caption("Flags: None")


def render_missing_fields(missing_fields: Sequence[str] | None) -> None:
    """Render the backend-computed missing-field list explicitly."""
    if missing_fields:
        st.warning(f"Missing fields: {format_missing_fields(list(missing_fields))}")
    else:
        st.caption("Missing fields: None")


def render_case_status(status: Any) -> None:
    """Render the current case status label."""
    labels = CASE_STATUS_LABELS
    if isinstance(status, str) and status in labels:
        text = labels[status]
    else:
        text = status_label(status if isinstance(status, str) else None, labels)
    st.markdown(f"**Case status:** {text}")


__all__ = [
    "render_case_status",
    "render_flags",
    "render_key_value",
    "render_metric_card",
    "render_metric_row",
    "render_missing_fields",
    "render_status_badge",
]
