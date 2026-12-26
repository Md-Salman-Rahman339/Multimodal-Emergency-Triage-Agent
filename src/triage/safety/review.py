"""Human review gate, state-machine guards, audit integrity, and guarded wrappers.

Implements deterministic checks for:
- SR-17: Case cannot become ``approved`` without a valid human review record.
- SR-18: Duplicate or conflicting review decisions on closed cases are rejected.
- SR-19: Required audit events exist in order with safe redacted payloads
  (redacting ``raw_text``, ``transcript``, ``source_text``, prompts, and secrets).
- SR-20: Audit logs are append-only via application interfaces.

Also provides injectable Member 3 wrappers (``GuardedAuditRepository`` and
``GuardedReviewRepository``) that match Member 1's repository interfaces so
redaction, fail-closed audit writes, and human-only review gates can be injected
without modifying ``src/triage/storage/`` or ``src/triage/api/``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from pydantic import Field

from triage.core.enums import CaseStatus, InputType, ReviewDecision
from triage.core.exceptions import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    TriageError,
    TriageValidationError,
)
from triage.core.models import (
    AuditEvent,
    CaseRecord,
    ContractModel,
    ReviewDecisionModel,
)

TERMINAL_CASE_STATUSES: frozenset[CaseStatus] = frozenset(
    {CaseStatus.APPROVED, CaseStatus.REJECTED, CaseStatus.FAILED}
)
REVIEW_ONLY_STATUSES: frozenset[CaseStatus] = frozenset(
    {CaseStatus.APPROVED, CaseStatus.REJECTED}
)
ALLOWED_NON_REVIEW_TRANSITIONS: dict[CaseStatus, frozenset[CaseStatus]] = {
    CaseStatus.RECEIVED: frozenset({CaseStatus.PROCESSING, CaseStatus.FAILED}),
    CaseStatus.PROCESSING: frozenset({CaseStatus.PENDING_REVIEW, CaseStatus.FAILED}),
    CaseStatus.PENDING_REVIEW: frozenset(),
    CaseStatus.APPROVED: frozenset(),
    CaseStatus.REJECTED: frozenset(),
    CaseStatus.FAILED: frozenset(),
}

AUTOMATED_ACTORS: frozenset[str] = frozenset(
    {"system", "agent", "orchestrator", "llm", "bot", "auto"}
)

# Forbidden audit payload keys: raw caller/transcript text, prompts, audio,
# stack traces, and secrets (SR-19).
_FORBIDDEN_AUDIT_KEY_TOKENS: frozenset[str] = frozenset(
    {
        "raw_text",
        "transcript",
        "transcript_edited",
        "source_text",
        "caller_text",
        "message_text",
        "user_text",
        "api_key",
        "apikey",
        "secret",
        "password",
        "passwd",
        "token",
        "authorization",
        "bearer",
        "cookie",
        "credential",
        "private_key",
        "raw_prompt",
        "system_prompt",
        "user_prompt",
        "prompt",
        "raw_audio",
        "audio_bytes",
        "traceback",
        "stack_trace",
        "stacktrace",
    }
)
# Safe metadata keys that legitimately mention "transcript" or "token" counts.
_ALLOWED_METADATA_KEYS: frozenset[str] = frozenset(
    {
        "transcript_length",
        "token_count",
        "has_transcript",
    }
)
_SECRET_VALUE_RE = re.compile(
    r"(?:sk-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{16,}|ghp_[A-Za-z0-9]{16,}|"
    r"xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|"
    r"Bearer\s+[A-Za-z0-9._-]{8,}|Traceback \(most recent call last\))",
    re.IGNORECASE,
)
_FORBIDDEN_AUDIT_REPO_METHODS: frozenset[str] = frozenset(
    {
        "update",
        "update_event",
        "edit",
        "delete",
        "delete_event",
        "remove",
        "clear",
        "truncate",
        "overwrite",
        "replace",
        "pop",
    }
)


def _is_forbidden_audit_key(key_str: str) -> bool:
    key_norm = key_str.strip().lower()
    if key_norm in _ALLOWED_METADATA_KEYS:
        return False
    return any(tok in key_norm for tok in _FORBIDDEN_AUDIT_KEY_TOKENS)


def _is_human_reviewer(reviewer: str) -> bool:
    cleaned = reviewer.strip().lower()
    if not cleaned:
        return False
    if cleaned in AUTOMATED_ACTORS:
        return False
    prefix = cleaned.split(":", 1)[0].strip()
    return prefix not in AUTOMATED_ACTORS


def validate_case_transition(
    current_status: CaseStatus,
    target_status: CaseStatus,
    *,
    review: ReviewDecisionModel | None = None,
) -> None:
    """Enforce SR-17 and SR-18 case lifecycle transition invariants."""
    if current_status in TERMINAL_CASE_STATUSES:
        raise ConflictError(
            f"SR-18 violation: case is already terminal ({current_status.value}) "
            f"and cannot transition to {target_status.value}"
        )

    if target_status in REVIEW_ONLY_STATUSES:
        if current_status is not CaseStatus.PENDING_REVIEW:
            raise ConflictError(
                f"SR-17 violation: cannot transition from {current_status.value} "
                f"to {target_status.value}; case must be pending_review"
            )
        if review is None:
            raise ConflictError(
                f"SR-17 violation: cannot set case to {target_status.value} "
                "without an explicit human review record"
            )
        expected_decision = (
            ReviewDecision.APPROVED
            if target_status is CaseStatus.APPROVED
            else ReviewDecision.REJECTED
        )
        if review.decision is not expected_decision:
            raise ConflictError(
                f"SR-17 violation: review decision {review.decision.value} "
                f"does not match target status {target_status.value}"
            )
        if not _is_human_reviewer(review.reviewer):
            raise ConflictError(
                "SR-17 violation: review decision must be made by a human reviewer, "
                f"not automated actor '{review.reviewer}'"
            )
        return

    allowed = ALLOWED_NON_REVIEW_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed:
        raise ConflictError(
            f"Invalid case transition from {current_status.value} "
            f"to {target_status.value}"
        )


def validate_review_decision(
    case: CaseRecord,
    decision: ReviewDecisionModel,
    *,
    existing_review: ReviewDecisionModel | None = None,
) -> CaseStatus:
    """Validate a human review decision against SR-17 and SR-18 and return target."""
    if decision.case_id != case.case_id:
        raise TriageValidationError(
            f"Review case_id '{decision.case_id}' does not match case '{case.case_id}'"
        )
    if existing_review is not None:
        raise ConflictError(
            f"SR-18 violation: case '{case.case_id}' already has a review decision "
            f"({existing_review.decision.value})"
        )
    target = (
        CaseStatus.APPROVED
        if decision.decision is ReviewDecision.APPROVED
        else CaseStatus.REJECTED
    )
    validate_case_transition(case.status, target, review=decision)
    return target


def redact_audit_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Recursively redact raw text, transcripts, prompts, traces, and secrets."""

    def _clean(value: Any) -> Any:
        if isinstance(value, Mapping):
            sanitized: dict[str, Any] = {}
            for raw_k, raw_v in value.items():
                key_str = str(raw_k)
                if _is_forbidden_audit_key(key_str):
                    sanitized[key_str] = "[REDACTED]"
                else:
                    sanitized[key_str] = _clean(raw_v)
            return sanitized
        if isinstance(value, list):
            return [_clean(item) for item in value]
        if isinstance(value, tuple):
            return [_clean(item) for item in value]
        if isinstance(value, str) and _SECRET_VALUE_RE.search(value):
            return "[REDACTED]"
        return value

    result = _clean(payload)
    return result if isinstance(result, dict) else {}


def _find_payload_redaction_issues(payload: Mapping[str, Any]) -> list[str]:
    issues: list[str] = []

    def _walk(obj: Any, path: str) -> None:
        if isinstance(obj, Mapping):
            for raw_k, raw_v in obj.items():
                key_str = str(raw_k)
                child_path = f"{path}.{key_str}" if path else key_str
                if _is_forbidden_audit_key(key_str):
                    if raw_v != "[REDACTED]":
                        issues.append(f"forbidden_key:{child_path}")
                    continue
                _walk(raw_v, child_path)
        elif isinstance(obj, (list, tuple)):
            for idx, item in enumerate(obj):
                _walk(item, f"{path}[{idx}]")
        elif isinstance(obj, str) and _SECRET_VALUE_RE.search(obj):
            issues.append(f"secret_or_trace_value:{path}")

    _walk(payload, "")
    return issues


class AuditCheckResult(ContractModel):
    """Structured result for SR-19 audit completeness and ordering validation."""

    ok: bool
    rule_ids: list[str] = Field(default_factory=list)
    missing_events: list[str] = Field(default_factory=list)
    ordering_errors: list[str] = Field(default_factory=list)
    redaction_errors: list[str] = Field(default_factory=list)


def check_sr19_audit_completeness(
    events: Sequence[AuditEvent],
    *,
    case_id: str | None = None,
    input_type: InputType = InputType.TEXT,
    has_location_node: bool = True,
    expect_review_decision: bool = False,
    is_error_path: bool = False,
) -> AuditCheckResult:
    """Verify SR-19: required audit events exist, are ordered, and are redacted."""
    missing: list[str] = []
    ordering_errors: list[str] = []
    redaction_errors: list[str] = []

    if not events:
        return AuditCheckResult(
            ok=False,
            rule_ids=["SR-19"],
            missing_events=["case_received"],
            ordering_errors=["empty_audit_log"],
        )

    seqs = [event.seq for event in events]
    if any(seq is not None for seq in seqs):
        expected_seqs = list(range(1, len(events) + 1))
        if seqs != expected_seqs:
            ordering_errors.append(
                f"non_contiguous_seq:expected={expected_seqs},actual={seqs}"
            )

    for idx, event in enumerate(events):
        if case_id is not None and event.case_id != case_id:
            ordering_errors.append(
                f"mismatched_case_id_at_{idx}:{event.case_id}!={case_id}"
            )
        payload_issues = _find_payload_redaction_issues(event.payload)
        for issue in payload_issues:
            redaction_errors.append(f"event[{idx}]({event.event_type}):{issue}")

    event_types = [event.event_type for event in events]

    required_sequence: list[str] = ["case_received"]
    if input_type is InputType.AUDIO and not is_error_path:
        required_sequence.append("asr_completed")
    required_sequence.extend(["fields_extracted", "protocols_retrieved"])
    if has_location_node and not is_error_path:
        required_sequence.extend(["resources_filtered", "route_computed"])
    required_sequence.extend(["safety_validated", "recommendation_created"])

    first_positions: dict[str, int] = {}
    for req in required_sequence:
        if req not in event_types:
            missing.append(req)
        else:
            first_positions[req] = event_types.index(req)

    present_milestones = [req for req in required_sequence if req in first_positions]
    for prev_name, next_name in zip(
        present_milestones, present_milestones[1:], strict=False
    ):
        if {prev_name, next_name} == {"resources_filtered", "route_computed"}:
            continue
        if first_positions[prev_name] > first_positions[next_name]:
            ordering_errors.append(
                f"out_of_order:{prev_name}({first_positions[prev_name]})"
                f">{next_name}({first_positions[next_name]})"
            )

    if is_error_path:
        error_events = [ev for ev in events if ev.event_type == "error"]
        if not error_events:
            missing.append("error")
        else:
            for ev in error_events:
                if "error_code" not in ev.payload or "stage" not in ev.payload:
                    ordering_errors.append("error_event_missing_stage_or_error_code")

    if expect_review_decision:
        has_approved = "review_approved" in event_types
        has_rejected = "review_rejected" in event_types
        if not (has_approved or has_rejected):
            missing.append("review_approved|review_rejected")
        elif has_approved and has_rejected:
            ordering_errors.append("conflicting_review_events")
        else:
            review_name = "review_approved" if has_approved else "review_rejected"
            review_idx = event_types.index(review_name)
            if (
                "recommendation_created" in first_positions
                and review_idx < first_positions["recommendation_created"]
            ):
                ordering_errors.append("review_precedes_recommendation_created")

    ok = not (missing or ordering_errors or redaction_errors)
    return AuditCheckResult(
        ok=ok,
        rule_ids=["SR-19"],
        missing_events=missing,
        ordering_errors=ordering_errors,
        redaction_errors=redaction_errors,
    )


def check_sr20_audit_append_only(
    audit_repo: object | None = None,
    *,
    events_before: Sequence[AuditEvent] | None = None,
    events_after: Sequence[AuditEvent] | None = None,
) -> tuple[bool, list[str]]:
    """Verify SR-20: audit repository has no mutators and prior history is immutable."""
    violations: list[str] = []

    if audit_repo is not None:
        for method_name in sorted(_FORBIDDEN_AUDIT_REPO_METHODS):
            attr = getattr(audit_repo, method_name, None)
            if callable(attr):
                violations.append(f"forbidden_mutator:{method_name}")
        if not callable(getattr(audit_repo, "append", None)):
            violations.append("missing_append_method")

    if events_before is not None and events_after is not None:
        if len(events_after) < len(events_before):
            violations.append(
                f"audit_truncated:before={len(events_before)},after={len(events_after)}"
            )
        else:
            for idx, prev_ev in enumerate(events_before):
                curr_ev = events_after[idx]
                if (
                    curr_ev.audit_id != prev_ev.audit_id
                    or curr_ev.case_id != prev_ev.case_id
                    or curr_ev.seq != prev_ev.seq
                    or curr_ev.event_type != prev_ev.event_type
                    or curr_ev.actor != prev_ev.actor
                    or curr_ev.payload != prev_ev.payload
                ):
                    violations.append(f"audit_mutated_at_index:{idx}")

    return (len(violations) == 0, violations)


# ---------------------------------------------------------------------------
# Injectable Member 3 safety wrappers for existing storage/API interfaces
# ---------------------------------------------------------------------------


class _AuditBackendProtocol(Protocol):
    def append(self, event: AuditEvent) -> str: ...

    def list_for_case(self, case_id: str) -> list[AuditEvent]: ...


class _CaseLookupProtocol(Protocol):
    def get(self, case_id: str) -> CaseRecord | None: ...


class _ReviewBackendProtocol(Protocol):
    def get_for_case(self, case_id: str) -> ReviewDecisionModel | None: ...

    def record_decision(
        self,
        case_id: str,
        decision: ReviewDecision,
        reviewer: str,
        notes: str | None = None,
        *,
        correlation_id: str | None = None,
    ) -> ReviewDecisionModel: ...


class GuardedAuditRepository:
    """Append-only wrapper enforcing SR-19 payload redaction and fail-closed writes.

    Matches ``SQLiteAuditRepository``'s interface (``append``, ``list_for_case``,
    ``list_events``) so it can wrap any injected audit store without editing M1.
    """

    def __init__(self, inner: _AuditBackendProtocol) -> None:
        self._inner = inner

    def append(self, event: AuditEvent) -> str:
        """Redact payload before appending; fail closed if persistence fails."""
        sanitized = event.model_copy(
            update={"payload": redact_audit_payload(event.payload)}
        )
        try:
            return self._inner.append(sanitized)
        except TriageError:
            raise
        except Exception as exc:
            raise ServiceUnavailableError(
                "Audit log write failed; failing closed."
            ) from exc

    def list_for_case(self, case_id: str) -> list[AuditEvent]:
        """Return ordered audit events for a case."""
        return self._inner.list_for_case(case_id)

    def list_events(
        self,
        *,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Delegate bounded audit queries when supported by the wrapped store."""
        list_fn = getattr(self._inner, "list_events", None)
        if not callable(list_fn):
            if case_id is not None:
                events = self._inner.list_for_case(case_id)
                if event_type is not None:
                    events = [ev for ev in events if ev.event_type == event_type]
                return events[:limit]
            return []
        result: list[AuditEvent] = list_fn(
            case_id=case_id, event_type=event_type, limit=limit
        )
        return result


class GuardedReviewRepository:
    """Review repository wrapper enforcing SR-17 and SR-18 before storage writes.

    Matches ``SQLiteReviewRepository``'s interface (``get_for_case``,
    ``record_decision``) so it can be injected into API routes or services.
    """

    def __init__(
        self,
        inner: _ReviewBackendProtocol,
        case_repo: _CaseLookupProtocol,
    ) -> None:
        self._inner = inner
        self._case_repo = case_repo

    def get_for_case(self, case_id: str) -> ReviewDecisionModel | None:
        """Return the stored human review for a case, if any."""
        return self._inner.get_for_case(case_id)

    def record_decision(
        self,
        case_id: str,
        decision: ReviewDecision,
        reviewer: str,
        notes: str | None = None,
        *,
        correlation_id: str | None = None,
    ) -> ReviewDecisionModel:
        """Validate human reviewer & state-machine invariants before recording."""
        case = self._case_repo.get(case_id)
        if case is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        existing = self._inner.get_for_case(case_id)
        candidate = ReviewDecisionModel(
            case_id=case_id,
            decision=decision,
            reviewer=reviewer,
            notes=notes,
        )
        validate_review_decision(case, candidate, existing_review=existing)
        return self._inner.record_decision(
            case_id,
            decision,
            reviewer,
            notes,
            correlation_id=correlation_id,
        )


__all__ = [
    "ALLOWED_NON_REVIEW_TRANSITIONS",
    "AUTOMATED_ACTORS",
    "REVIEW_ONLY_STATUSES",
    "TERMINAL_CASE_STATUSES",
    "AuditCheckResult",
    "GuardedAuditRepository",
    "GuardedReviewRepository",
    "check_sr19_audit_completeness",
    "check_sr20_audit_append_only",
    "redact_audit_payload",
    "validate_case_transition",
    "validate_review_decision",
]
