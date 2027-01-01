"""Tests for unknown-aware formatting helpers."""

from __future__ import annotations

import math

from app.utils.formatting import (
    NOT_MEASURED_LABEL,
    UNKNOWN_LABEL,
    display_unknown,
    format_algorithm,
    format_ambulance_status,
    format_audit_payload,
    format_breathing,
    format_case_status,
    format_confidence,
    format_consciousness,
    format_duration_ms,
    format_flags,
    format_hospital_status,
    format_input_type,
    format_minutes,
    format_missing_fields,
    format_number,
    format_ratio_as_percent,
    format_similarity,
    format_timestamp,
    truncate_text,
)


def test_display_unknown_handles_missing_and_empty_values() -> None:
    assert display_unknown(None) == UNKNOWN_LABEL
    assert display_unknown("   ") == UNKNOWN_LABEL
    assert display_unknown("") == UNKNOWN_LABEL
    assert display_unknown([]) == UNKNOWN_LABEL
    assert display_unknown({}) == UNKNOWN_LABEL
    assert display_unknown(0) == "0"
    assert display_unknown(False) == "No"
    assert display_unknown(True) == "Yes"
    assert display_unknown("  value ", unknown_label="None") == "value"
    assert display_unknown(None, unknown_label=NOT_MEASURED_LABEL) == (
        NOT_MEASURED_LABEL
    )


def test_format_number_rejects_non_finite_and_boolean_values() -> None:
    assert format_number(None) == UNKNOWN_LABEL
    assert format_number(True) == UNKNOWN_LABEL
    assert format_number("not-a-number") == UNKNOWN_LABEL
    assert format_number(math.nan) == UNKNOWN_LABEL
    assert format_number(math.inf) == UNKNOWN_LABEL
    assert format_number(12.345, digits=2) == "12.35"
    assert format_number(0, digits=1) == "0.0"


def test_format_units_and_ratios() -> None:
    assert format_minutes(None) == UNKNOWN_LABEL
    assert format_minutes(12.34) == "12.3 min"
    assert format_similarity(0.82345) == "0.823"
    assert format_duration_ms(3.5) == "3.50 ms"
    assert format_ratio_as_percent(0.5) == "50.0%"
    assert format_ratio_as_percent(0) == "0.0%"
    assert format_ratio_as_percent(1) == "100.0%"
    assert format_ratio_as_percent(-0.1) == UNKNOWN_LABEL
    assert format_ratio_as_percent(1.5) == UNKNOWN_LABEL
    assert format_ratio_as_percent("bad") == UNKNOWN_LABEL


def test_format_confidence_is_marked_model_reported_and_uncalibrated() -> None:
    assert format_confidence(None) == UNKNOWN_LABEL
    assert format_confidence(0.82) == "0.82 (model-reported, uncalibrated)"


def test_format_timestamp_normalizes_to_explicit_utc() -> None:
    assert format_timestamp(None) == UNKNOWN_LABEL
    assert format_timestamp("") == UNKNOWN_LABEL
    assert format_timestamp("2027-01-01T12:30:15Z") == "2027-01-01 12:30:15 UTC"
    assert format_timestamp("2027-01-01T18:30:15+06:00") == ("2027-01-01 12:30:15 UTC")
    assert format_timestamp("2027-01-01T12:30:15") == "2027-01-01 12:30:15 UTC"
    assert format_timestamp("not-a-date") == "not-a-date"


def test_status_and_vocabulary_labels() -> None:
    assert format_case_status("pending_review") == "Pending review"
    assert format_case_status(None) == UNKNOWN_LABEL
    assert format_ambulance_status("available") == "Available"
    assert format_hospital_status("diversion") == "Diversion"
    assert format_input_type("audio") == "Audio"
    assert format_consciousness("unknown") == "Unknown"
    assert format_breathing("difficult") == "Difficult"
    assert format_algorithm("astar") == "A*"
    assert format_algorithm("custom_unknown") == "Custom Unknown"


def test_missing_fields_and_flags_display_explicit_values() -> None:
    assert format_missing_fields(None) == UNKNOWN_LABEL
    assert format_missing_fields([]) == "None"
    assert format_missing_fields(["age_years", "breathing"]) == ("Age, Breathing")
    assert format_missing_fields(["custom_field"]) == "custom_field"
    assert format_flags(None) == UNKNOWN_LABEL
    assert format_flags([]) == "None"
    assert format_flags(["requires_review", "sr-01"]) == "requires_review, sr-01"


def test_truncate_text_preserves_short_values_and_shortens_long_ones() -> None:
    assert truncate_text(None) == UNKNOWN_LABEL
    assert truncate_text("short", limit=10) == "short"
    assert truncate_text("abcdefghij", limit=10) == "abcdefghij"
    assert truncate_text("abcdefghijk", limit=10) == "abcdefg..."
    assert truncate_text("abcdefghijk", limit=3) == "abc"


def test_format_audit_payload_is_deterministic_and_truncated() -> None:
    assert format_audit_payload(None) == "{}"
    assert format_audit_payload({"b": 1, "a": 2}) == '{"a": 2, "b": 1}'
    rendered = format_audit_payload({"long": "x" * 200}, limit=30)
    assert len(rendered) <= 30
    assert rendered.endswith("...")
    assert format_audit_payload({"bad": object()}) != UNKNOWN_LABEL
