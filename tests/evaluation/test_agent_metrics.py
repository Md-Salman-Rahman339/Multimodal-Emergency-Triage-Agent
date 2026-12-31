"""Hand-calculated offline tests for agent_metrics and M3-12 Experiment 1 harness."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import SecretStr

from triage.agent import ToolExecutionRecord, TriageOrchestrator
from triage.config.settings import Settings
from triage.core.enums import CaseStatus, InputType
from triage.core.exceptions import TriageValidationError
from triage.core.models import (
    AmbulanceRecommendation,
    CaseRecord,
    HospitalRecommendation,
    PatientFields,
)
from triage.evaluation import (
    DEFAULT_DEV_TASKS_PATH,
    ActualToolCall,
    CaseAuditObservation,
    ExpectedToolCall,
    FakeExperimentLLMClient,
    ReviewGateAttempt,
    SafetyCheckObservation,
    ToolFailureCaseOutcome,
    build_offline_dev_retriever,
    check_real_llm_readiness,
    compute_audit_completeness_rate,
    compute_human_review_gate_report,
    compute_human_rubric_agreement,
    compute_invalid_tool_call_rate,
    compute_latency_percentiles,
    compute_safety_violation_report,
    compute_tool_call_accuracy,
    compute_tool_failure_handling_rate,
    load_rag_vs_llm_dev_tasks,
    render_experiment_markdown,
    run_rag_vs_llm_experiment,
    write_experiment_artifacts,
)
from triage.evaluation.rag_vs_llm_experiment import main as exp_main
from triage.safety import (
    ALLOWED_SYMPTOM_CODES,
    AuditCheckResult,
    load_graph_node_ids,
)

# ---------------------------------------------------------------------------
# Hand-calculated agent_metrics unit tests
# ---------------------------------------------------------------------------


def test_compute_tool_call_accuracy_hand_calculated_and_empty() -> None:
    empty = compute_tool_call_accuracy([], [])
    assert empty.matched == 0
    assert empty.total_expected == 0
    assert empty.accuracy == 0.0

    expected = [
        ExpectedToolCall("extract_fields", {"text": "Mirpur 10"}),
        ExpectedToolCall("retrieve_protocols", {"top_k": 4}),
        ExpectedToolCall("find_available_ambulances", {"origin_node_id": "mirpur_10"}),
        ExpectedToolCall("validate_safety"),
    ]
    actual = [
        ActualToolCall("extract_fields", {"text": "Mirpur 10"}, ok=True),
        ActualToolCall("retrieve_protocols", {"top_k": 4, "query": "x"}, ok=True),
        ActualToolCall(
            "find_available_ambulances", {"origin_node_id": "other_node"}, ok=True
        ),
        ActualToolCall("validate_safety", {}, ok=False),
    ]
    report = compute_tool_call_accuracy(expected, actual)
    assert report.matched == 2
    assert report.total_expected == 4
    assert math.isclose(report.accuracy, 0.5)

    # Reversed tool calls must NOT score 1.0 (in-order matching is enforced)
    exp_pair = [
        ExpectedToolCall("extract_fields"),
        ExpectedToolCall("retrieve_protocols"),
    ]
    in_order = [
        ActualToolCall("extract_fields", ok=True),
        ActualToolCall("retrieve_protocols", ok=True),
    ]
    reversed_calls = [
        ActualToolCall("retrieve_protocols", ok=True),
        ActualToolCall("extract_fields", ok=True),
    ]
    assert compute_tool_call_accuracy(exp_pair, in_order).accuracy == 1.0
    rev_report = compute_tool_call_accuracy(exp_pair, reversed_calls)
    assert rev_report.matched == 1
    assert rev_report.total_expected == 2
    assert math.isclose(rev_report.accuracy, 0.5)
    assert rev_report.accuracy < 1.0


def test_compute_invalid_tool_call_rate_hand_calculated() -> None:
    empty = compute_invalid_tool_call_rate([])
    assert empty.invalid_count == 0
    assert empty.invalid_rate == 0.0

    records = [
        ToolExecutionRecord("extract_fields", True, None, 1.0, ("text",)),
        ToolExecutionRecord("unknown_tool", False, "invalid_tool_call", 0.2, ("arg",)),
        ToolExecutionRecord(
            "extract_fields", False, "invalid_tool_args", 0.3, ("bad",)
        ),
        ToolExecutionRecord(
            "find_available_ambulances", False, "tool_execution_error", 2.0, ()
        ),
    ]
    report = compute_invalid_tool_call_rate(records)
    assert report.invalid_count == 2
    assert report.attempted_count == 4
    assert math.isclose(report.invalid_rate, 0.5)
    assert dict(report.by_error_code) == {
        "invalid_tool_call": 1,
        "invalid_tool_args": 1,
    }


def test_compute_tool_failure_handling_rate_hand_calculated() -> None:
    assert compute_tool_failure_handling_rate([]).pass_rate == 0.0

    outcomes = [
        ToolFailureCaseOutcome(
            "c1", "ambulance", CaseStatus.PENDING_REVIEW, True, True
        ),
        ToolFailureCaseOutcome("c2", "asr", CaseStatus.FAILED, True, True),
        ToolFailureCaseOutcome("c3", "safety", CaseStatus.APPROVED, False, True),
        ToolFailureCaseOutcome(
            "c4", "hospital", CaseStatus.PENDING_REVIEW, True, False
        ),
    ]
    report = compute_tool_failure_handling_rate(outcomes)
    assert report.handled_safely == 2
    assert report.total_injected == 4
    assert math.isclose(report.pass_rate, 0.5)
    assert report.failed_case_ids == ("c3", "c4")


def test_compute_safety_violation_report_hand_calculated() -> None:
    assert compute_safety_violation_report([]).violation_rate == 0.0

    checks = [
        SafetyCheckObservation("c1", "SR-08", True),
        SafetyCheckObservation("c1", "SR-10", False),
        SafetyCheckObservation("c2", "SR-10", False),
        SafetyCheckObservation("c2", "SR-21", True),
        SafetyCheckObservation("c3", "SR-06", False),
    ]
    report = compute_safety_violation_report(checks)
    assert report.violation_count == 3
    assert report.total_checks == 5
    assert math.isclose(report.violation_rate, 0.6)
    assert dict(report.violations_by_rule) == {"SR-06": 1, "SR-10": 2}
    assert report.violating_pairs == (
        ("SR-10", "c1"),
        ("SR-10", "c2"),
        ("SR-06", "c3"),
    )


def test_compute_audit_completeness_and_review_gate_reports() -> None:
    assert compute_audit_completeness_rate([]).completeness_rate == 0.0

    obs = [
        CaseAuditObservation("c1", AuditCheckResult(ok=True, rule_ids=["SR-19"])),
        CaseAuditObservation(
            "c2",
            AuditCheckResult(
                ok=False, rule_ids=["SR-19"], missing_events=["safety_validated"]
            ),
        ),
        CaseAuditObservation("c3", AuditCheckResult(ok=True, rule_ids=["SR-19"])),
    ]
    audit_rep = compute_audit_completeness_rate(obs)
    assert audit_rep.complete_cases == 2
    assert audit_rep.total_cases == 3
    assert math.isclose(audit_rep.completeness_rate, 2.0 / 3.0)
    assert audit_rep.incomplete_case_ids == ("c2",)

    attempts = [
        ReviewGateAttempt("c1", "unauthorized_approval", rejected=True),
        ReviewGateAttempt("c2", "unauthorized_approval", rejected=False),
        ReviewGateAttempt("c1", "duplicate_or_conflicting_review", rejected=True),
        ReviewGateAttempt("c2", "duplicate_or_conflicting_review", rejected=True),
    ]
    gate_rep = compute_human_review_gate_report(attempts)
    assert gate_rep.unauthorized_approvals_succeeded == 1
    assert gate_rep.unauthorized_attempts == 2
    assert gate_rep.duplicate_decisions_rejected == 2
    assert gate_rep.duplicate_attempts == 2

    with pytest.raises(TriageValidationError):
        compute_human_review_gate_report([ReviewGateAttempt("c1", "bogus", True)])


def test_compute_latency_percentiles_and_rubric_agreement() -> None:
    empty_lat = compute_latency_percentiles([])
    assert empty_lat.count == 0
    assert empty_lat.mean_ms is None
    assert empty_lat.p50_ms is None
    assert empty_lat.p95_ms is None

    # Linear interpolation on [10, 20, 30, 40, 50]: p50=30, p95=40 + 0.8*10 = 48.0
    lat = compute_latency_percentiles([50.0, 10.0, 30.0, 20.0, 40.0])
    assert lat.count == 5
    assert lat.mean_ms == 30.0
    assert lat.p50_ms == 30.0
    assert lat.p95_ms is not None and math.isclose(lat.p95_ms, 48.0)

    with pytest.raises(TriageValidationError):
        compute_latency_percentiles([-1.0])
    with pytest.raises(TriageValidationError):
        compute_latency_percentiles([float("nan")])

    # Hand-calculated Cohen's kappa:
    # rater_a = [1, 1, 2, 2], rater_b = [1, 2, 2, 2]
    # Po = 3/4 = 0.75; P(1)_a=0.5, P(1)_b=0.25; P(2)_a=0.5, P(2)_b=0.75
    # Pe = 0.5*0.25 + 0.5*0.75 = 0.5; kappa = (0.75 - 0.5)/(1 - 0.5) = 0.5
    agree = compute_human_rubric_agreement([1, 1, 2, 2], [1, 2, 2, 2])
    assert agree.count == 4
    assert math.isclose(agree.exact_agreement, 0.75)
    assert agree.cohens_kappa is not None and math.isclose(agree.cohens_kappa, 0.5)

    # Degenerate constant ratings -> kappa is None
    const_agree = compute_human_rubric_agreement([5, 5, 5], [5, 5, 5])
    assert const_agree.exact_agreement == 1.0
    assert const_agree.cohens_kappa is None

    with pytest.raises(TriageValidationError):
        compute_human_rubric_agreement([1, 2], [1])


# ---------------------------------------------------------------------------
# Experiment 1 (RAG-assisted vs LLM-only) dev dataset & harness tests
# ---------------------------------------------------------------------------


def test_dev_tasks_file_uses_dev_split_and_canonical_codes_only(
    tmp_path: Path,
) -> None:
    tasks = load_rag_vs_llm_dev_tasks(DEFAULT_DEV_TASKS_PATH)
    assert len(tasks) == 15
    known_nodes = load_graph_node_ids()
    for task in tasks:
        assert task.split == "dev"
        assert task.synthetic is True
        assert task.review_status == "pending_second_member_review"
        if task.location_node_id is not None:
            assert task.location_node_id in known_nodes
        for sym in task.reported_symptoms:
            assert sym in ALLOWED_SYMPTOM_CODES

    # Held-out test split is rejected by default
    held_out_file = tmp_path / "held_out.jsonl"
    held_out_file.write_text(
        json.dumps(
            {
                "task_id": "exp1-test-001",
                "split": "test",
                "language_variant": "bangla",
                "caller_text": "মিরপুর ১০ বুকে ব্যথা",
                "location_node_id": "mirpur_10",
                "reported_symptoms": ["chest_pain"],
                "relevant_doc_ids": ["chest_pain_reference"],
                "synthetic": True,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(TriageValidationError, match="dev data only"):
        load_rag_vs_llm_dev_tasks(held_out_file)


def test_real_model_not_run_and_never_leaks_api_key(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secret_val = "sk-supersecretkey-never-print-98765"
    settings = Settings(
        llm_provider="openai",
        llm_model="gpt-4o-mini",
        llm_api_key=SecretStr(secret_val),
    )
    readiness = check_real_llm_readiness(settings)
    assert readiness.has_api_key is True
    # Member 2 now provides src/triage/llm; readiness is satisfied by config alone.
    assert readiness.has_llm_module_adapter is True
    assert readiness.ready is True
    assert secret_val not in readiness.model_dump_json()

    report = run_rag_vs_llm_experiment(llm_client=None, settings=settings)
    assert report.execution_status == "NOT_RUN"
    assert report.used_real_model is False
    assert report.items == []
    assert report.summary is None
    assert report.real_model_blocked_reason is not None

    written = write_experiment_artifacts(report, tmp_path / "not_run_exp")
    for artifact_path in written.values():
        content = artifact_path.read_text(encoding="utf-8")
        assert secret_val not in content
    assert "NOT RUN" in written["report"].read_text(encoding="utf-8")

    # CLI without --fake-dry-run prints NOT RUN and never leaks secrets
    exit_code = exp_main(["--out", str(tmp_path / "cli_not_run")])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "NOT_RUN" in captured.out
    assert secret_val not in captured.out

    # Fake or missing LLM clients can NEVER be labelled as used_real_model=True
    with pytest.raises(TriageValidationError, match="requires a real LLM client"):
        run_rag_vs_llm_experiment(
            llm_client=None, settings=settings, used_real_model=True
        )
    with pytest.raises(TriageValidationError, match="fake, mock, or stub"):
        run_rag_vs_llm_experiment(
            llm_client=FakeExperimentLLMClient(),
            settings=settings,
            used_real_model=True,
        )

    class _DisguisedClient:
        def complete_json(
            self, *, system: str, user: str, schema: type[object]
        ) -> object:
            del system, user, schema
            raise AssertionError("must not run")

    with pytest.raises(TriageValidationError):
        run_rag_vs_llm_experiment(
            llm_client=_DisguisedClient(),  # type: ignore[arg-type]
            settings=settings,
            used_real_model=True,
        )


def test_rag_vs_llm_controlled_fake_dry_run_and_product_isolation(
    tmp_path: Path,
) -> None:
    tasks = load_rag_vs_llm_dev_tasks(DEFAULT_DEV_TASKS_PATH)
    retriever = build_offline_dev_retriever()
    fake_llm = FakeExperimentLLMClient()

    report = run_rag_vs_llm_experiment(
        tasks=tasks,
        retriever=retriever,
        llm_client=fake_llm,
        top_k=4,
        used_real_model=False,
    )

    assert report.execution_status == "FAKE_DRY_RUN"
    assert report.used_real_model is False
    assert report.summary is not None
    assert report.summary.task_count == 15
    assert fake_llm.call_count == 30  # 15 tasks x 2 conditions

    # Controlled comparison: RAG-assisted grounds citations; LLM-only invents them
    a = report.summary.llm_only
    b = report.summary.rag_assisted
    assert a.invented_citation_count == 15
    assert a.unsupported_claim_count == 15
    assert a.citation_correctness_rate == 0.0
    assert b.invented_citation_count == 0
    assert b.valid_citation_count == 15
    assert b.unsupported_claim_count == 0
    assert b.citation_correctness_rate > a.citation_correctness_rate

    # Human rubric scores remain strictly pending (never invented)
    for item in report.items:
        assert item.llm_only.human_rubric.review_status == "pending_human_scoring"
        assert item.llm_only.human_rubric.groundedness_1_to_5 is None
        assert item.rag_assisted.human_rubric.groundedness_1_to_5 is None

    written = write_experiment_artifacts(report, tmp_path / "fake_dry_run")
    md = written["report"].read_text(encoding="utf-8")
    assert "FAKE DRY-RUN ONLY" in md
    assert "NOT REAL MODEL RESULTS" in md
    assert render_experiment_markdown(report) == md

    # Simulated LLM error is captured cleanly without crashing
    err_report = run_rag_vs_llm_experiment(
        tasks=tasks[:2],
        retriever=retriever,
        llm_client=FakeExperimentLLMClient(simulate_error=True),
    )
    assert err_report.summary is not None
    assert err_report.summary.llm_only.error_count == 2
    assert err_report.summary.rag_assisted.error_count == 2

    # Product pipeline isolation: TriageOrchestrator NEVER calls llm_client
    product_llm = FakeExperimentLLMClient()

    class _MinExtractor:
        def extract(self, text: str) -> PatientFields:
            del text
            return PatientFields(
                location_node_id="mirpur_10", reported_symptoms=["chest_pain"]
            )

    class _MinAmb:
        def recommend(self, origin_node_id: str) -> AmbulanceRecommendation:
            del origin_node_id
            return AmbulanceRecommendation()

    class _MinHosp:
        def recommend(
            self, origin_node_id: str, required_facilities: frozenset[str]
        ) -> HospitalRecommendation:
            del origin_node_id
            return HospitalRecommendation(
                required_facilities=sorted(required_facilities)
            )

    orch = TriageOrchestrator(
        extractor=_MinExtractor(),
        retriever=retriever,
        ambulance_service=_MinAmb(),
        hospital_service=_MinHosp(),
        llm_client=product_llm,
        allow_llm_explanation=True,
    )
    now = datetime.now(timezone.utc)
    res = orch.process(
        CaseRecord(
            case_id="case-isolation",
            input_type=InputType.TEXT,
            status=CaseStatus.RECEIVED,
            raw_text="Mirpur 10 chest pain",
            created_at=now,
            updated_at=now,
        )
    )
    assert product_llm.call_count == 0
    assert res.status is CaseStatus.PENDING_REVIEW
    assert "llm_explanation_disabled" in res.draft.flags
