"""Deterministic escalation policy for human operator review (academic simulation).

Follows ``docs/14_SAFETY_ENGINEERING.md`` section 4:
- Every case in this academic simulation requires human review
  (``requires_review`` is unconditionally ``True``; there is no auto-approve).
- Escalation priority is strictly an operator review-queue priority, **not** a
  clinical triage level, medical score, or diagnosis.
- **Monotonicity invariant:** Missing data must never lower urgency/escalation
  priority. Masking any known field to unknown/missing always yields an
  escalation priority greater than or equal to the complete-field case.
"""

from __future__ import annotations

from collections.abc import Sequence
from enum import Enum

from pydantic import Field, field_validator

from triage.core.enums import Breathing, Consciousness
from triage.core.models import (
    AmbulanceRecommendation,
    ContractModel,
    HospitalRecommendation,
    PatientFields,
    RetrievedChunk,
    SafetyResult,
)

# Documented high-attention synthetic symptom labels from the project schema
# (no invented numeric medical thresholds).
HIGH_ATTENTION_SYMPTOMS: frozenset[str] = frozenset(
    {
        "chest_pain",
        "breathing_difficulty",
        "bleeding",
        "burn",
    }
)

_FAILURE_OR_CONFLICT_FLAGS: frozenset[str] = frozenset(
    {
        "asr_failed",
        "asr_empty_or_error",
        "extraction_failed",
        "extraction_invalid",
        "retrieval_failed",
        "ambulance_tool_failed",
        "hospital_tool_failed",
        "safety_validator_failed",
        "safety_validation_error",
        "field_conflict",
        "invalid_citation",
        "llm_unverified_value",
        "diagnosis_or_treatment_content",
        "unapproved_free_text",
        "ineligible_ambulance_selected",
        "unreachable_resource_selected",
        "ineligible_hospital_selected",
        "missing_exclusion_reason",
        "ineligible_substitution",
        "unverified_resource",
        "nondeterministic_required_facilities",
        "review_gate_bypass_attempt",
        "routing_without_location",
        "invalid_summary_directive",
        "input_limit_exceeded",
        "missing_location",
        "no_eligible_ambulance",
        "no_eligible_hospital",
    }
)


class EscalationPriority(str, Enum):
    """Academic operator review-queue priority (never a clinical triage level)."""

    STANDARD_REVIEW = "standard_review"
    ELEVATED_REVIEW = "elevated_review"
    URGENT_REVIEW = "urgent_review"


ESCALATION_PRIORITY_ORDER: dict[EscalationPriority, int] = {
    EscalationPriority.STANDARD_REVIEW: 0,
    EscalationPriority.ELEVATED_REVIEW: 1,
    EscalationPriority.URGENT_REVIEW: 2,
}


def priority_rank(priority: EscalationPriority) -> int:
    """Return numeric ordering rank for monotonicity comparisons."""
    return ESCALATION_PRIORITY_ORDER[priority]


class EscalationDecision(ContractModel):
    """Structured escalation decision attached to operator review workflows."""

    requires_review: bool = True
    priority: EscalationPriority
    reasons: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)

    @field_validator("requires_review")
    @classmethod
    def _always_require_review(cls, value: bool) -> bool:
        if value is not True:
            raise ValueError("escalation decision must always require human review")
        return value


def _dedupe(items: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return ordered


def evaluate_escalation(
    fields: PatientFields,
    *,
    safety: SafetyResult | None = None,
    ambulance: AmbulanceRecommendation | None = None,
    hospitals: HospitalRecommendation | None = None,
    sources: Sequence[RetrievedChunk] = (),
    asr_status: str | None = None,
    asr_confidence: float | None = None,
    confidence_threshold: float | None = None,
    flags: Sequence[str] = (),
) -> EscalationDecision:
    """Deterministically evaluate review escalation without lowering urgency on gaps.

    ``confidence_threshold`` is an optional policy parameter (for example from
    ``Settings.escalation_confidence_threshold``), not a calibrated clinical
    probability. When omitted (``None``), confidence thresholding is inactive.
    """
    reasons: list[str] = []
    urgent = False
    elevated = False

    missing: list[str] = [str(name) for name in fields.compute_missing_fields()]

    # Critical unknown/missing fields escalate conservatively to URGENT_REVIEW so
    # removing any known field can never reduce review urgency.
    if fields.location_node_id is None or "location" in missing:
        reasons.append("missing_location")
        urgent = True
    if not fields.reported_symptoms or "reported_symptoms" in missing:
        reasons.append("missing_reported_symptoms")
        urgent = True
    if fields.consciousness is Consciousness.UNKNOWN:
        reasons.append("missing_consciousness")
        urgent = True
    elif fields.consciousness is Consciousness.UNCONSCIOUS:
        reasons.append("unconscious_reported")
        urgent = True

    if fields.breathing is Breathing.UNKNOWN:
        reasons.append("missing_breathing")
        urgent = True
    elif fields.breathing in {Breathing.ABSENT, Breathing.DIFFICULT}:
        reasons.append(f"breathing_{fields.breathing.value}")
        urgent = True

    if fields.age_years is None or "age_years" in missing:
        reasons.append("missing_age_years")
        elevated = True

    if missing:
        reasons.append("missing_required_fields")

    reported_set = {symptom.strip().lower() for symptom in fields.reported_symptoms}
    if reported_set & HIGH_ATTENTION_SYMPTOMS:
        reasons.append("high_attention_symptom_reported")
        urgent = True

    # Resource & retrieval checks
    if ambulance is not None and ambulance.selected_ambulance_id is None:
        reasons.append("no_eligible_ambulance")
        urgent = True
    if hospitals is not None and not hospitals.ranked:
        reasons.append("no_eligible_hospital")
        urgent = True
    if not sources:
        reasons.append("no_sources")
        elevated = True

    # ASR state
    if asr_status is not None and asr_status != "ok":
        reasons.append("asr_not_ok")
        urgent = True

    # Optional configured policy confidence threshold (never a clinical threshold).
    if confidence_threshold is not None:
        if fields.confidence is None:
            reasons.append("missing_extraction_confidence")
            elevated = True
        elif fields.confidence < confidence_threshold:
            reasons.append("low_extraction_confidence")
            elevated = True
        if asr_status is not None:
            if asr_confidence is None:
                reasons.append("missing_asr_confidence")
                elevated = True
            elif asr_confidence < confidence_threshold:
                reasons.append("low_asr_confidence")
                elevated = True

    # Safety result & external flags
    combined_flags = _dedupe(
        [
            *flags,
            *(safety.flags if safety is not None else ()),
        ]
    )
    if safety is not None and safety.blocked:
        reasons.append("safety_blocked")
        urgent = True
    for flag in combined_flags:
        if flag in _FAILURE_OR_CONFLICT_FLAGS:
            reasons.append(flag)
            urgent = True
        else:
            reasons.append(flag)
            elevated = True

    if urgent:
        priority = EscalationPriority.URGENT_REVIEW
    elif elevated:
        priority = EscalationPriority.ELEVATED_REVIEW
    else:
        priority = EscalationPriority.STANDARD_REVIEW

    return EscalationDecision(
        requires_review=True,
        priority=priority,
        reasons=_dedupe(reasons),
        missing_fields=missing,
    )


__all__ = [
    "ESCALATION_PRIORITY_ORDER",
    "HIGH_ATTENTION_SYMPTOMS",
    "EscalationDecision",
    "EscalationPriority",
    "evaluate_escalation",
    "priority_rank",
]
