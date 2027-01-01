"""Table rendering components backed by pandas for the Streamlit dashboard."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import streamlit as st

from app.utils.formatting import (
    display_unknown,
    format_audit_payload,
    format_timestamp,
)


def normalize_table_rows(
    rows: Sequence[Mapping[str, Any]],
    columns: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Convert API rows into display rows using explicit unknown values."""
    keys = list(columns.keys()) if columns is not None else None
    normalized: list[dict[str, Any]] = []
    for row in rows:
        source = dict(row) if isinstance(row, Mapping) else {}
        row_keys = list(source.keys()) if keys is None else keys
        normalized.append({key: display_unknown(source.get(key)) for key in row_keys})
    return normalized


def render_data_table(
    rows: Sequence[Mapping[str, Any]],
    columns: Mapping[str, str] | None = None,
    *,
    empty_message: str = "No data available.",
) -> None:
    """Render rows as a DataFrame, showing an empty state when absent."""
    if not rows:
        st.info(empty_message)
        return
    import pandas as pd

    normalized = normalize_table_rows(rows, columns)
    frame = pd.DataFrame(normalized)
    if columns is not None:
        frame = frame.rename(columns=dict(columns))
    st.dataframe(frame, use_container_width=True, hide_index=True)


def build_audit_rows(events: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Convert audit events into deterministic display rows."""
    rows: list[dict[str, Any]] = []
    for event in events:
        if not isinstance(event, Mapping):
            continue
        rows.append(
            {
                "seq": display_unknown(event.get("seq")),
                "created_at": format_timestamp(event.get("created_at")),
                "event_type": display_unknown(event.get("event_type")),
                "actor": display_unknown(event.get("actor")),
                "payload": format_audit_payload(event.get("payload")),
                "correlation_id": display_unknown(event.get("correlation_id")),
            }
        )
    return rows


def render_audit_table(
    events: Sequence[Mapping[str, Any]],
    *,
    empty_message: str = "No audit events recorded.",
) -> None:
    """Render ordered audit events with safe payload formatting."""
    rows = build_audit_rows(events)
    if not rows:
        st.info(empty_message)
        return
    render_data_table(
        rows,
        columns={
            "seq": "Seq",
            "created_at": "Created (UTC)",
            "event_type": "Event",
            "actor": "Actor",
            "payload": "Payload",
            "correlation_id": "Correlation ID",
        },
    )


__all__ = [
    "build_audit_rows",
    "normalize_table_rows",
    "render_audit_table",
    "render_data_table",
]
