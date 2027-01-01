"""Pure aggregation helpers for the Emergency Control Center page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.utils.formatting import (
    format_case_status,
    format_input_type,
    format_timestamp,
)


def count_statuses(rows: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """Count non-empty status values from API-backed rows."""
    counts: dict[str, int] = {}
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        status = row.get("status")
        if isinstance(status, str) and status.strip():
            key = status.strip()
            counts[key] = counts.get(key, 0) + 1
    return counts


def summarize_ambulances(ambulances: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize simulated ambulance statuses from the API listing."""
    counts = count_statuses(ambulances)
    return {
        "total": len(ambulances),
        "available": counts.get("available", 0),
        "status_counts": counts,
    }


def summarize_hospitals(hospitals: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Summarize simulated hospital open/ED statuses from the API listing."""
    counts = count_statuses(hospitals)
    ed_active_open = 0
    for hospital in hospitals:
        if (
            isinstance(hospital, Mapping)
            and hospital.get("status") == "open"
            and hospital.get("ed_active") is True
        ):
            ed_active_open += 1
    return {
        "total": len(hospitals),
        "open": counts.get("open", 0),
        "ed_active_open": ed_active_open,
        "status_counts": counts,
    }


def session_case_status_counts(
    recent_cases: Sequence[Mapping[str, Any]],
) -> dict[str, int]:
    """Count case statuses in session history (populated from API responses)."""
    counts: dict[str, int] = {}
    for case in recent_cases:
        if not isinstance(case, Mapping):
            continue
        status = case.get("status")
        if isinstance(status, str) and status.strip():
            key = status.strip()
            counts[key] = counts.get(key, 0) + 1
    return counts


def pending_review_count(recent_cases: Sequence[Mapping[str, Any]]) -> int:
    """Count session cases currently pending review."""
    return session_case_status_counts(recent_cases).get("pending_review", 0)


def build_recent_case_rows(
    recent_cases: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build table rows for session-recent case summaries."""
    rows: list[dict[str, Any]] = []
    for case in recent_cases:
        if not isinstance(case, Mapping):
            continue
        case_id = case.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            continue
        rows.append(
            {
                "case_id": case_id.strip(),
                "status": format_case_status(case.get("status")),
                "input_type": format_input_type(case.get("input_type")),
                "created_at": format_timestamp(case.get("created_at")),
            }
        )
    return rows


def selected_case_flags(case_detail: Mapping[str, Any] | None) -> list[str]:
    """Return displayed flags for the selected case detail, if any."""
    if not isinstance(case_detail, Mapping):
        return []
    flags = case_detail.get("flags")
    if not isinstance(flags, list):
        return []
    return [str(flag) for flag in flags]


def build_control_center_overview(
    *,
    recent_cases: Sequence[Mapping[str, Any]],
    ambulances: Sequence[Mapping[str, Any]],
    hospitals: Sequence[Mapping[str, Any]],
    case_detail: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute all control-center display values from API/session payloads."""
    ambulance_summary = summarize_ambulances(ambulances)
    hospital_summary = summarize_hospitals(hospitals)
    status_counts = session_case_status_counts(recent_cases)
    flags = selected_case_flags(case_detail)
    return {
        "total_session_cases": len(build_recent_case_rows(recent_cases)),
        "pending_review_cases": status_counts.get("pending_review", 0),
        "available_ambulances": ambulance_summary["available"],
        "open_hospitals": hospital_summary["open"],
        "ed_active_open_hospitals": hospital_summary["ed_active_open"],
        "selected_case_flags": flags,
        "case_status_counts": status_counts,
        "ambulance_status_counts": ambulance_summary["status_counts"],
        "recent_case_rows": build_recent_case_rows(recent_cases),
        "ambulance_total": ambulance_summary["total"],
        "hospital_total": hospital_summary["total"],
    }


__all__ = [
    "build_control_center_overview",
    "build_recent_case_rows",
    "count_statuses",
    "pending_review_count",
    "selected_case_flags",
    "session_case_status_counts",
    "summarize_ambulances",
    "summarize_hospitals",
]
