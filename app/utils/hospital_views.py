"""Pure display helpers for the Hospital Recommendation page."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.utils.formatting import (
    UNKNOWN_LABEL,
    display_unknown,
    format_hospital_status,
    format_minutes,
    format_similarity,
    format_timestamp,
    truncate_text,
)


def format_facilities(facilities: Any) -> str:
    """Render facility availability as explicit text, never color-only."""
    if not isinstance(facilities, Mapping) or not facilities:
        return UNKNOWN_LABEL
    parts = [
        f"{name}: {'Yes' if available else 'No'}"
        for name, available in sorted(facilities.items())
    ]
    return ", ".join(parts)


def hospital_lookup(
    hospitals: Sequence[Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Index simulated hospitals by ``hospital_id`` from the API listing."""
    lookup: dict[str, dict[str, Any]] = {}
    for hospital in hospitals:
        if not isinstance(hospital, Mapping):
            continue
        hospital_id = hospital.get("hospital_id")
        if isinstance(hospital_id, str) and hospital_id.strip():
            lookup[hospital_id.strip()] = dict(hospital)
    return lookup


def build_hospital_rows(
    hospitals: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build the full simulated hospital directory table rows."""
    rows: list[dict[str, Any]] = []
    for hospital in hospitals:
        if not isinstance(hospital, Mapping):
            continue
        hospital_id = hospital.get("hospital_id")
        if not isinstance(hospital_id, str) or not hospital_id.strip():
            continue
        rows.append(
            {
                "hospital_id": hospital_id.strip(),
                "name": display_unknown(hospital.get("name")),
                "node_id": display_unknown(hospital.get("node_id")),
                "status": format_hospital_status(hospital.get("status")),
                "ed_active": display_unknown(hospital.get("ed_active")),
                "ed_beds_free": display_unknown(hospital.get("ed_beds_free")),
                "capacity": display_unknown(hospital.get("capacity")),
                "facilities": format_facilities(hospital.get("facilities")),
            }
        )
    return rows


def hospital_entries(case_detail: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Return stored hospital ranking entries from case detail."""
    if not isinstance(case_detail, Mapping):
        return []
    entries = case_detail.get("hospital_entries")
    if not isinstance(entries, list):
        return []
    return [dict(entry) for entry in entries if isinstance(entry, Mapping)]


def _entry_sort_key(entry: Mapping[str, Any]) -> int:
    rank = entry.get("rank")
    return rank if isinstance(rank, int) and not isinstance(rank, bool) else 10**9


def build_ranked_hospital_rows(
    case_detail: Mapping[str, Any] | None,
    hospitals: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build rows for API-eligible ranked hospitals (no UI eligibility logic)."""
    lookup = hospital_lookup(hospitals)
    rows: list[dict[str, Any]] = []
    entries = [
        entry
        for entry in hospital_entries(case_detail)
        if entry.get("eligible") is True
    ]
    for entry in sorted(entries, key=_entry_sort_key):
        hospital_id = str(entry.get("hospital_id") or "")
        hospital = lookup.get(hospital_id, {})
        rows.append(
            {
                "rank": display_unknown(entry.get("rank")),
                "hospital_id": display_unknown(hospital_id),
                "name": display_unknown(hospital.get("name")),
                "status": format_hospital_status(hospital.get("status")),
                "ed_beds_free": display_unknown(hospital.get("ed_beds_free")),
                "estimated_cost_min": format_minutes(entry.get("estimated_cost_min")),
                "reason": display_unknown(entry.get("reason")),
            }
        )
    return rows


def build_excluded_hospital_rows(
    case_detail: Mapping[str, Any] | None,
    hospitals: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Build rows for exclusion entries with their API-provided reasons."""
    lookup = hospital_lookup(hospitals)
    rows: list[dict[str, Any]] = []
    entries = [
        entry
        for entry in hospital_entries(case_detail)
        if entry.get("eligible") is False
    ]
    for entry in sorted(entries, key=_entry_sort_key):
        hospital_id = str(entry.get("hospital_id") or "")
        hospital = lookup.get(hospital_id, {})
        rows.append(
            {
                "hospital_id": display_unknown(hospital_id),
                "name": display_unknown(hospital.get("name")),
                "status": format_hospital_status(hospital.get("status")),
                "reason": display_unknown(entry.get("reason")),
            }
        )
    return rows


def build_citation_rows(case_detail: Mapping[str, Any] | None) -> list[dict[str, Any]]:
    """Build citation rows from stored recommendation sources."""
    if not isinstance(case_detail, Mapping):
        return []
    raw_sources = case_detail.get("sources")
    if not isinstance(raw_sources, list):
        return []
    rows: list[dict[str, Any]] = []
    for source in raw_sources:
        if not isinstance(source, Mapping):
            continue
        rows.append(
            {
                "rank": display_unknown(source.get("rank")),
                "chunk_id": display_unknown(source.get("chunk_id")),
                "similarity": format_similarity(source.get("similarity_score")),
                "cited_text": truncate_text(source.get("cited_text"), limit=180),
            }
        )
    return rows


def build_recommendation_explanation(
    case_detail: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Extract stored recommendation summary, reasons and metadata."""
    if not isinstance(case_detail, Mapping):
        return {}
    recommendation = case_detail.get("recommendation")
    if not isinstance(recommendation, Mapping):
        return {}
    reasons = recommendation.get("reasons")
    reasons_text = (
        "; ".join(str(item) for item in reasons)
        if isinstance(reasons, list) and reasons
        else "None reported"
    )
    return {
        "recommendation_id": display_unknown(recommendation.get("recommendation_id")),
        "status": display_unknown(recommendation.get("status")),
        "summary": display_unknown(recommendation.get("summary")),
        "selected_hospital_id": display_unknown(
            recommendation.get("selected_hospital_id")
        ),
        "selected_ambulance_id": display_unknown(
            recommendation.get("selected_ambulance_id")
        ),
        "reasons": reasons_text,
        "flags": recommendation.get("flags")
        if isinstance(recommendation.get("flags"), list)
        else [],
        "created_at": format_timestamp(recommendation.get("created_at")),
        "updated_at": format_timestamp(recommendation.get("updated_at")),
    }


def build_hospital_overview(
    case_detail: Mapping[str, Any] | None,
    hospitals: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Assemble hospital recommendation display values from API payloads only."""
    entries = hospital_entries(case_detail)
    return {
        "hospital_rows": build_hospital_rows(hospitals),
        "ranked_rows": build_ranked_hospital_rows(case_detail, hospitals),
        "excluded_rows": build_excluded_hospital_rows(case_detail, hospitals),
        "citation_rows": build_citation_rows(case_detail),
        "explanation": build_recommendation_explanation(case_detail),
        "has_recommendation": isinstance(
            case_detail.get("recommendation")
            if isinstance(case_detail, Mapping)
            else None,
            Mapping,
        ),
        "has_hospital_entries": bool(entries),
        "has_excluded": any(entry.get("eligible") is False for entry in entries),
        "has_ranked": any(entry.get("eligible") is True for entry in entries),
    }


__all__ = [
    "build_citation_rows",
    "build_excluded_hospital_rows",
    "build_hospital_overview",
    "build_hospital_rows",
    "build_ranked_hospital_rows",
    "build_recommendation_explanation",
    "format_facilities",
    "hospital_entries",
    "hospital_lookup",
]
