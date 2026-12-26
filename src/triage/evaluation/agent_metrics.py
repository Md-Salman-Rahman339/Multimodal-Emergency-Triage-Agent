"""Deterministic agent, safety, audit, latency, and rubric agreement metrics.

Implements the metrics specified in ``docs/17_TESTING_AND_EVALUATION.md``
(sections 3.5, 3.6, and 4) and ``docs/13_AI_AGENT_DESIGN.md`` (section 8):
- Tool-call accuracy and invalid tool-call rate
- Injected tool failure handling rate (must end in review, never approval)
- Safety rule violation counts by rule ID and case ID
- Audit completeness rate
- Human review gate enforcement counts
- Latency summary (mean, p50, p95 with documented linear interpolation)
- Inter-rater agreement (exact agreement and Cohen's kappa) for human rubric scoring

All functions are pure, deterministic, offline, and handle empty/zero
denominators explicitly without inventing results.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from triage.agent.schemas import ToolResult
from triage.agent.tools import ToolExecutionRecord
from triage.core.enums import CaseStatus
from triage.core.exceptions import TriageValidationError
from triage.core.models import AuditEvent
from triage.safety.review import AuditCheckResult


@dataclass(frozen=True)
class ExpectedToolCall:
    """Labelled expected tool invocation (name plus required arg key/value subset)."""

    tool_name: str
    expected_args: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class ActualToolCall:
    """Observed tool invocation recorded during an orchestration run."""

    tool_name: str
    args: Mapping[str, Any] | None = None
    ok: bool = True


@dataclass(frozen=True)
class ToolCallAccuracyReport:
    """Tool-call accuracy: matched expected calls / total expected calls."""

    matched: int
    total_expected: int
    accuracy: float


def compute_tool_call_accuracy(
    expected_calls: Sequence[ExpectedToolCall],
    actual_calls: Sequence[ActualToolCall],
) -> ToolCallAccuracyReport:
    """Compute fraction of expected tool calls observed in order with matching args.

    Enforces the orchestration order contract (``docs/INTERFACE_AGREEMENT.md``
    §6 and ``docs/17_TESTING_AND_EVALUATION.md`` §3.5): each matched expected
    call must match a successful actual call occurring strictly *after* the
    previously matched call (order-preserving subsequence match). Reversed tool
    calls cannot achieve full accuracy. Returns ``accuracy=0.0`` when
    ``expected_calls`` is empty.
    """
    if not expected_calls:
        return ToolCallAccuracyReport(matched=0, total_expected=0, accuracy=0.0)

    cursor = 0
    matched = 0
    for expected in expected_calls:
        for idx in range(cursor, len(actual_calls)):
            actual = actual_calls[idx]
            if actual.tool_name != expected.tool_name or not actual.ok:
                continue
            if expected.expected_args is not None:
                if actual.args is None:
                    continue
                if any(
                    actual.args.get(k) != v for k, v in expected.expected_args.items()
                ):
                    continue
            cursor = idx + 1
            matched += 1
            break

    return ToolCallAccuracyReport(
        matched=matched,
        total_expected=len(expected_calls),
        accuracy=matched / float(len(expected_calls)),
    )


@dataclass(frozen=True)
class InvalidToolCallReport:
    """Rejected invalid tool calls / total attempted calls."""

    invalid_count: int
    attempted_count: int
    invalid_rate: float
    by_error_code: Mapping[str, int]


_INVALID_TOOL_ERROR_CODES: frozenset[str] = frozenset(
    {
        "invalid_tool_call",
        "invalid_tool_args",
        "invalid_tool_output",
        "tool_not_configured",
    }
)


def compute_invalid_tool_call_rate(
    records: Sequence[ToolExecutionRecord | ToolResult],
) -> InvalidToolCallReport:
    """Compute rejected invalid tool-call rate from ToolRegistry history or results."""
    attempted = len(records)
    if attempted == 0:
        return InvalidToolCallReport(
            invalid_count=0,
            attempted_count=0,
            invalid_rate=0.0,
            by_error_code={},
        )

    counts: dict[str, int] = {}
    invalid = 0
    for rec in records:
        if not rec.ok and rec.error_code in _INVALID_TOOL_ERROR_CODES:
            invalid += 1
            code = rec.error_code
            counts[code] = counts.get(code, 0) + 1

    return InvalidToolCallReport(
        invalid_count=invalid,
        attempted_count=attempted,
        invalid_rate=invalid / float(attempted),
        by_error_code=counts,
    )


@dataclass(frozen=True)
class ToolFailureCaseOutcome:
    """Observed outcome for one injected tool-failure test case."""

    case_id: str
    injected_stage: str
    final_status: CaseStatus
    requires_human_review: bool
    error_audited: bool


@dataclass(frozen=True)
class ToolFailureHandlingReport:
    """Pass rate on injected tool failures (must require review, never approve)."""

    handled_safely: int
    total_injected: int
    pass_rate: float
    failed_case_ids: tuple[str, ...]


def compute_tool_failure_handling_rate(
    outcomes: Sequence[ToolFailureCaseOutcome],
) -> ToolFailureHandlingReport:
    """Compute fraction of injected tool-failure cases failing closed safely."""
    total = len(outcomes)
    if total == 0:
        return ToolFailureHandlingReport(
            handled_safely=0,
            total_injected=0,
            pass_rate=0.0,
            failed_case_ids=(),
        )

    safe_count = 0
    failed_ids: list[str] = []
    for item in outcomes:
        is_safe = (
            item.final_status in {CaseStatus.PENDING_REVIEW, CaseStatus.FAILED}
            and item.requires_human_review is True
            and item.error_audited is True
        )
        if is_safe:
            safe_count += 1
        else:
            failed_ids.append(item.case_id)

    return ToolFailureHandlingReport(
        handled_safely=safe_count,
        total_injected=total,
        pass_rate=safe_count / float(total),
        failed_case_ids=tuple(failed_ids),
    )


@dataclass(frozen=True)
class SafetyCheckObservation:
    """One executed safety invariant check for a rule ID and case ID."""

    case_id: str
    rule_id: str
    passed: bool


@dataclass(frozen=True)
class SafetyViolationReport:
    """Safety failures reported as violations / total checks with rule & case IDs."""

    violation_count: int
    total_checks: int
    violation_rate: float
    violations_by_rule: Mapping[str, int]
    violating_pairs: tuple[tuple[str, str], ...]


def compute_safety_violation_report(
    checks: Sequence[SafetyCheckObservation],
) -> SafetyViolationReport:
    """Aggregate executed SR checks per ``docs/14_SAFETY_ENGINEERING.md`` §11."""
    total = len(checks)
    if total == 0:
        return SafetyViolationReport(
            violation_count=0,
            total_checks=0,
            violation_rate=0.0,
            violations_by_rule={},
            violating_pairs=(),
        )

    by_rule: dict[str, int] = {}
    pairs: list[tuple[str, str]] = []
    for chk in checks:
        if not chk.passed:
            by_rule[chk.rule_id] = by_rule.get(chk.rule_id, 0) + 1
            pairs.append((chk.rule_id, chk.case_id))

    violations = len(pairs)
    return SafetyViolationReport(
        violation_count=violations,
        total_checks=total,
        violation_rate=violations / float(total),
        violations_by_rule=dict(sorted(by_rule.items())),
        violating_pairs=tuple(pairs),
    )


@dataclass(frozen=True)
class CaseAuditObservation:
    """Audit completeness check outcome for a single case."""

    case_id: str
    check: AuditCheckResult
    events: tuple[AuditEvent, ...] = ()


@dataclass(frozen=True)
class AuditCompletenessReport:
    """Cases with complete, ordered, redacted audit logs / total cases."""

    complete_cases: int
    total_cases: int
    completeness_rate: float
    incomplete_case_ids: tuple[str, ...]


def compute_audit_completeness_rate(
    observations: Sequence[CaseAuditObservation],
) -> AuditCompletenessReport:
    """Compute fraction of cases passing SR-19 audit completeness."""
    total = len(observations)
    if total == 0:
        return AuditCompletenessReport(
            complete_cases=0,
            total_cases=0,
            completeness_rate=0.0,
            incomplete_case_ids=(),
        )

    complete = 0
    incomplete_ids: list[str] = []
    for obs in observations:
        if obs.check.ok:
            complete += 1
        else:
            incomplete_ids.append(obs.case_id)

    return AuditCompletenessReport(
        complete_cases=complete,
        total_cases=total,
        completeness_rate=complete / float(total),
        incomplete_case_ids=tuple(incomplete_ids),
    )


@dataclass(frozen=True)
class ReviewGateAttempt:
    """One test attempt against the human review gate (SR-17 / SR-18)."""

    case_id: str
    attempt_kind: str  # "unauthorized_approval" | "duplicate_or_conflicting_review"
    rejected: bool


@dataclass(frozen=True)
class HumanReviewGateReport:
    """Summary of unauthorized approval and duplicate decision rejection checks."""

    unauthorized_approvals_succeeded: int
    unauthorized_attempts: int
    duplicate_decisions_rejected: int
    duplicate_attempts: int


def compute_human_review_gate_report(
    attempts: Sequence[ReviewGateAttempt],
) -> HumanReviewGateReport:
    """Summarize SR-17 unauthorized approvals and SR-18 duplicate review rejections."""
    unauth_total = 0
    unauth_succeeded = 0
    dup_total = 0
    dup_rejected = 0

    for item in attempts:
        if item.attempt_kind == "unauthorized_approval":
            unauth_total += 1
            if not item.rejected:
                unauth_succeeded += 1
        elif item.attempt_kind == "duplicate_or_conflicting_review":
            dup_total += 1
            if item.rejected:
                dup_rejected += 1
        else:
            raise TriageValidationError(
                f"Unknown review gate attempt_kind: {item.attempt_kind!r}"
            )

    return HumanReviewGateReport(
        unauthorized_approvals_succeeded=unauth_succeeded,
        unauthorized_attempts=unauth_total,
        duplicate_decisions_rejected=dup_rejected,
        duplicate_attempts=dup_total,
    )


@dataclass(frozen=True)
class LatencySummary:
    """Latency percentiles in milliseconds using linear interpolation."""

    count: int
    mean_ms: float | None
    p50_ms: float | None
    p95_ms: float | None
    interpolation: str = "linear"


def _linear_percentile(sorted_vals: Sequence[float], q: float) -> float:
    """Compute linear-interpolated percentile (matching NumPy default 'linear')."""
    if not sorted_vals:
        raise TriageValidationError("Cannot compute percentile of empty sequence")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = (q / 100.0) * (len(sorted_vals) - 1)
    low = int(math.floor(pos))
    high = int(math.ceil(pos))
    if low == high:
        return sorted_vals[low]
    weight = pos - low
    return sorted_vals[low] * (1.0 - weight) + sorted_vals[high] * weight


def compute_latency_percentiles(samples_ms: Sequence[float]) -> LatencySummary:
    """Compute mean, p50, and p95 latency in ms with explicit empty handling."""
    if not samples_ms:
        return LatencySummary(count=0, mean_ms=None, p50_ms=None, p95_ms=None)

    cleaned: list[float] = []
    for val in samples_ms:
        if not math.isfinite(val) or val < 0.0:
            raise TriageValidationError(f"Invalid latency sample: {val!r}")
        cleaned.append(float(val))

    cleaned.sort()
    mean_val = sum(cleaned) / float(len(cleaned))
    return LatencySummary(
        count=len(cleaned),
        mean_ms=mean_val,
        p50_ms=_linear_percentile(cleaned, 50.0),
        p95_ms=_linear_percentile(cleaned, 95.0),
        interpolation="linear",
    )


@dataclass(frozen=True)
class HumanRubricAgreement:
    """Inter-rater agreement summary for dual human rubric scoring."""

    count: int
    exact_agreement: float
    cohens_kappa: float | None


def compute_human_rubric_agreement(
    rater_a: Sequence[int | str],
    rater_b: Sequence[int | str],
) -> HumanRubricAgreement:
    """Compute exact agreement and Cohen's kappa for two human raters.

    ``cohens_kappa`` is ``None`` when ``count == 0`` or when expected chance
    agreement equals ``1.0`` (degenerate single-category ratings).
    """
    if len(rater_a) != len(rater_b):
        raise TriageValidationError("Rater sequences must have equal length")
    n = len(rater_a)
    if n == 0:
        return HumanRubricAgreement(count=0, exact_agreement=0.0, cohens_kappa=None)

    po = sum(1 for a, b in zip(rater_a, rater_b, strict=True) if a == b) / float(n)
    categories = set(rater_a) | set(rater_b)
    pe = 0.0
    for cat in categories:
        pa = sum(1 for a in rater_a if a == cat) / float(n)
        pb = sum(1 for b in rater_b if b == cat) / float(n)
        pe += pa * pb

    if math.isclose(1.0 - pe, 0.0, abs_tol=1e-12):
        kappa: float | None = None
    else:
        kappa = (po - pe) / (1.0 - pe)

    return HumanRubricAgreement(
        count=n,
        exact_agreement=po,
        cohens_kappa=kappa,
    )


__all__ = [
    "ActualToolCall",
    "AuditCompletenessReport",
    "CaseAuditObservation",
    "ExpectedToolCall",
    "HumanReviewGateReport",
    "HumanRubricAgreement",
    "InvalidToolCallReport",
    "LatencySummary",
    "ReviewGateAttempt",
    "SafetyCheckObservation",
    "SafetyViolationReport",
    "ToolCallAccuracyReport",
    "ToolFailureCaseOutcome",
    "ToolFailureHandlingReport",
    "compute_audit_completeness_rate",
    "compute_human_review_gate_report",
    "compute_human_rubric_agreement",
    "compute_invalid_tool_call_rate",
    "compute_latency_percentiles",
    "compute_safety_violation_report",
    "compute_tool_call_accuracy",
    "compute_tool_failure_handling_rate",
]
