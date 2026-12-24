"""Contract tests for shared enums, Pydantic models and domain exceptions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from triage.core.enums import (
    Algorithm,
    AmbulanceStatus,
    Breathing,
    CaseStatus,
    Consciousness,
    ExtractionMethod,
    HospitalStatus,
    InputType,
    RecommendationStatus,
    ReviewDecision,
    VehicleType,
)
from triage.core.exceptions import (
    ConflictError,
    InternalError,
    NotFoundError,
    PayloadTooLargeError,
    ServiceUnavailableError,
    TriageError,
    TriageValidationError,
    UnsupportedMediaTypeError,
)
from triage.core.models import (
    DEFAULT_DISCLAIMER,
    AmbulanceInfo,
    AmbulanceRecommendation,
    AuditEvent,
    CaseRecord,
    ContractModel,
    ExcludedResource,
    ExtractionResult,
    HospitalCandidate,
    HospitalInfo,
    HospitalRecommendation,
    OrchestrationResult,
    PatientFields,
    Recommendation,
    RecommendationDraft,
    RetrievedChunk,
    ReviewDecisionModel,
    RouteResult,
    SafetyResult,
    TranscriptResult,
    TranscriptSegment,
)

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)


def _case_data(**overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "case_id": "case-001",
        "input_type": InputType.TEXT,
        "status": CaseStatus.RECEIVED,
        "created_at": NOW,
        "updated_at": NOW,
    }
    data.update(overrides)
    return data


def _found_route() -> RouteResult:
    return RouteResult(
        found=True,
        path_node_ids=["node-origin", "node-destination"],
        cost_min=6.5,
        distance_km=2.4,
        explored_nodes=4,
        runtime_ms=0.5,
    )


def _unfound_route() -> RouteResult:
    return RouteResult(found=False, explored_nodes=2, runtime_ms=0.1)


def _chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="doc-001::c0001",
        doc_id="doc-001",
        title="Synthetic chest pain reference",
        source_name="Synthetic academic corpus",
        section_path="Assessment",
        text="Synthetic educational excerpt only.",
        similarity=0.87,
        rank=1,
    )


def _hospital_candidate(rank: int = 1) -> HospitalCandidate:
    return HospitalCandidate(
        hospital_id="hosp-001",
        name="Synthetic General Hospital",
        rank=rank,
        estimated_cost_min=9.2,
        route=_found_route(),
        reasons=["open", "required facilities available"],
    )


def _draft() -> RecommendationDraft:
    return RecommendationDraft(
        summary="Synthetic draft summary for human review.",
        extracted_fields=PatientFields(
            location_text="Mirpur 10",
            location_node_id="node-origin",
            reported_symptoms=["chest_pain"],
            age_years=45,
            consciousness=Consciousness.CONSCIOUS,
            breathing=Breathing.DIFFICULT,
        ),
        sources=[_chunk()],
        ambulance=AmbulanceRecommendation(
            selected_ambulance_id="amb-001",
            selected_route=_found_route(),
            candidates=["amb-001"],
        ),
        hospitals=HospitalRecommendation(ranked=[_hospital_candidate()]),
        flags=["requires_review"],
    )


def test_all_enum_values_match_documented_wire_values() -> None:
    assert [member.value for member in InputType] == ["text", "audio"]
    assert [member.value for member in CaseStatus] == [
        "received",
        "processing",
        "pending_review",
        "approved",
        "rejected",
        "failed",
    ]
    assert [member.value for member in Consciousness] == [
        "conscious",
        "unconscious",
        "unknown",
    ]
    assert [member.value for member in Breathing] == [
        "normal",
        "difficult",
        "absent",
        "unknown",
    ]
    assert [member.value for member in ExtractionMethod] == [
        "regex",
        "llm",
        "hybrid",
        "operator",
    ]
    assert [member.value for member in ReviewDecision] == ["approved", "rejected"]
    assert [member.value for member in Algorithm] == ["astar", "dijkstra"]
    assert [member.value for member in AmbulanceStatus] == [
        "available",
        "busy",
        "offline",
        "maintenance",
    ]
    assert [member.value for member in HospitalStatus] == [
        "open",
        "diversion",
        "closed",
    ]
    assert [member.value for member in RecommendationStatus] == [
        "draft",
        "pending_review",
        "approved",
        "rejected",
    ]
    assert [member.value for member in VehicleType] == [
        "basic",
        "advanced",
        "cardiac",
    ]


def test_contract_models_forbid_extra_fields() -> None:
    assert ContractModel.model_config.get("extra") == "forbid"
    with pytest.raises(ValidationError):
        PatientFields(unexpected_field="value")
    with pytest.raises(ValidationError):
        CaseRecord(**_case_data(unexpected_field="value"))
    with pytest.raises(ValidationError):
        AuditEvent(event_type="case_received", actor="system", extra=True)


def test_patient_fields_preserves_unknowns_and_derives_missing_fields() -> None:
    fields = PatientFields()

    assert fields.location_text is None
    assert fields.location_node_id is None
    assert fields.reported_symptoms == []
    assert fields.age_years is None
    assert fields.consciousness is Consciousness.UNKNOWN
    assert fields.breathing is Breathing.UNKNOWN
    assert fields.extraction_method is ExtractionMethod.REGEX
    assert fields.confidence is None
    assert fields.missing_fields == [
        "location",
        "reported_symptoms",
        "age_years",
        "consciousness",
        "breathing",
    ]


def test_patient_fields_computes_missing_fields_from_present_values() -> None:
    fields = PatientFields(
        location_text="Mirpur 10",
        reported_symptoms=["chest_pain"],
        age_years=45,
        consciousness=Consciousness.CONSCIOUS,
        breathing=Breathing.DIFFICULT,
    )

    assert fields.missing_fields == []

    partial = PatientFields(
        location_text="Mirpur 10",
        reported_symptoms=["chest_pain"],
        age_years=45,
        consciousness=Consciousness.UNKNOWN,
        breathing=Breathing.UNKNOWN,
    )
    assert partial.missing_fields == ["consciousness", "breathing"]


def test_patient_fields_accepts_explicit_matching_missing_fields() -> None:
    fields = PatientFields(
        reported_symptoms=["chest_pain"],
        missing_fields=["location", "age_years", "consciousness", "breathing"],
    )

    assert fields.missing_fields == [
        "location",
        "age_years",
        "consciousness",
        "breathing",
    ]


def test_patient_fields_rejects_mismatched_missing_fields() -> None:
    with pytest.raises(ValidationError, match="missing_fields"):
        PatientFields(reported_symptoms=["chest_pain"], missing_fields=["location"])
    with pytest.raises(ValidationError, match="missing_fields"):
        PatientFields(missing_fields=[])


@pytest.mark.parametrize("age", [0, 45, 120])
def test_patient_fields_accepts_age_boundaries(age: int) -> None:
    fields = PatientFields(age_years=age)

    assert fields.age_years == age
    assert "age_years" not in fields.missing_fields


@pytest.mark.parametrize("age", [-1, 121])
def test_patient_fields_rejects_out_of_range_age(age: int) -> None:
    with pytest.raises(ValidationError):
        PatientFields(age_years=age)


@pytest.mark.parametrize("confidence", [0.0, 0.5, 1.0])
def test_patient_fields_accepts_confidence_bounds(confidence: float) -> None:
    assert PatientFields(confidence=confidence).confidence == confidence


@pytest.mark.parametrize("confidence", [-0.01, 1.01])
def test_patient_fields_rejects_invalid_confidence(confidence: float) -> None:
    with pytest.raises(ValidationError):
        PatientFields(confidence=confidence)


def test_patient_fields_rejects_empty_strings_invalid_enums_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        PatientFields(location_text="   ")
    with pytest.raises(ValidationError):
        PatientFields(location_node_id=" ")
    with pytest.raises(ValidationError):
        PatientFields(reported_symptoms=["   "])
    with pytest.raises(ValidationError):
        PatientFields(consciousness="coma")
    with pytest.raises(ValidationError):
        PatientFields(breathing="labored")
    with pytest.raises(ValidationError):
        PatientFields(extraction_method="manual")


def test_patient_fields_round_trip_preserves_bangla_and_unknowns() -> None:
    fields = PatientFields(
        location_text="\u09ae\u09bf\u09b0\u09aa\u09c1\u09b0 \u09e7\u09e6",
        reported_symptoms=["chest_pain", "breathing_difficulty"],
        consciousness=Consciousness.UNKNOWN,
        breathing=Breathing.DIFFICULT,
        extraction_method=ExtractionMethod.HYBRID,
        confidence=0.72,
    )

    dumped = fields.model_dump(mode="json")
    assert dumped["consciousness"] == "unknown"
    assert dumped["breathing"] == "difficult"
    assert dumped["extraction_method"] == "hybrid"
    assert isinstance(dumped["location_text"], str)
    assert PatientFields.model_validate(dumped) == fields


def test_transcript_result_round_trip_with_segments() -> None:
    result = TranscriptResult(
        text="Synthetic Bangla transcript for testing.",
        language="bn",
        language_probability=0.91,
        duration_sec=7.2,
        runtime_ms=850.4,
        model_name="faster-whisper-small",
        segments=[
            TranscriptSegment(
                start_sec=0.0,
                end_sec=2.5,
                text="Synthetic Bangla transcript",
                avg_logprob=-0.2,
            ),
            TranscriptSegment(start_sec=2.5, end_sec=7.2, text="for testing."),
        ],
        status="ok",
    )

    dumped = result.model_dump(mode="json")
    assert dumped["status"] == "ok"
    assert len(dumped["segments"]) == 2
    assert TranscriptResult.model_validate(dumped) == result


def test_transcript_result_allows_empty_status() -> None:
    result = TranscriptResult(
        text="",
        duration_sec=0.0,
        runtime_ms=0.0,
        model_name="fake-asr",
        status="empty",
    )

    assert result.segments == []
    assert result.language is None
    assert result.error is None


def test_transcript_result_rejects_invalid_values() -> None:
    with pytest.raises(ValidationError):
        TranscriptResult(
            text="x",
            duration_sec=-1.0,
            runtime_ms=1.0,
            model_name="model",
            status="ok",
        )
    with pytest.raises(ValidationError):
        TranscriptResult(
            text="x",
            duration_sec=1.0,
            runtime_ms=-1.0,
            model_name="model",
            status="ok",
        )
    with pytest.raises(ValidationError):
        TranscriptResult(
            text="x",
            duration_sec=1.0,
            runtime_ms=1.0,
            model_name="model",
            status="failed",
        )
    with pytest.raises(ValidationError):
        TranscriptResult(
            text="x",
            duration_sec=1.0,
            runtime_ms=1.0,
            model_name="model",
            status="ok",
            language_probability=1.2,
        )
    with pytest.raises(ValidationError):
        TranscriptResult(
            text="x",
            duration_sec=1.0,
            runtime_ms=1.0,
            model_name="  ",
            status="ok",
        )


def test_transcript_segment_rejects_reversed_time_range() -> None:
    with pytest.raises(ValidationError, match="end_sec"):
        TranscriptSegment(start_sec=5.0, end_sec=4.9, text="segment")
    assert (
        TranscriptSegment(start_sec=1.0, end_sec=1.0, text="zero duration").end_sec
        == 1.0
    )


def test_case_record_round_trip_with_nested_patient_fields() -> None:
    fields = PatientFields(
        location_text="Mirpur 10",
        location_node_id="node-origin",
        reported_symptoms=["chest_pain"],
        age_years=45,
        consciousness=Consciousness.CONSCIOUS,
        breathing=Breathing.DIFFICULT,
    )
    record = CaseRecord(
        **_case_data(
            case_id=" case-001 ",
            status=CaseStatus.PENDING_REVIEW,
            raw_text="Synthetic Bangla emergency description.",
            patient_fields=fields,
            asr_metadata={"model_name": "fake-asr", "duration_sec": 7.2},
        )
    )

    assert record.case_id == "case-001"
    dumped = record.model_dump(mode="json")
    assert dumped["input_type"] == "text"
    assert dumped["status"] == "pending_review"
    assert dumped["created_at"].endswith("Z")
    assert dumped["patient_fields"]["location_node_id"] == "node-origin"
    assert CaseRecord.model_validate(dumped) == record


def test_case_record_preserves_optional_none_fields() -> None:
    record = CaseRecord(**_case_data())

    assert record.raw_text is None
    assert record.audio_ref is None
    assert record.transcript is None
    assert record.transcript_edited is None
    assert record.patient_fields is None
    assert record.asr_metadata is None


def test_case_record_requires_utc_aware_timestamps() -> None:
    with pytest.raises(ValidationError, match="timezone-aware UTC"):
        CaseRecord(
            **_case_data(created_at=datetime(2026, 12, 24, 12, 0), updated_at=NOW)
        )
    with pytest.raises(ValidationError, match="timezone-aware UTC"):
        CaseRecord(
            **_case_data(
                created_at=datetime(
                    2026, 12, 24, 12, 0, tzinfo=timezone(timedelta(hours=6))
                )
            )
        )


def test_case_record_rejects_updated_before_created() -> None:
    earlier = NOW - timedelta(minutes=1)
    with pytest.raises(ValidationError, match="updated_at"):
        CaseRecord(**_case_data(updated_at=earlier))


def test_case_record_rejects_invalid_ids_enums_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        CaseRecord(**_case_data(case_id="   "))
    with pytest.raises(ValidationError):
        CaseRecord(**_case_data(input_type="video"))
    with pytest.raises(ValidationError):
        CaseRecord(**_case_data(status="pending"))
    with pytest.raises(ValidationError):
        CaseRecord(**_case_data(extra_field="not allowed"))


def test_retrieved_chunk_round_trip_and_validation() -> None:
    chunk = _chunk()

    dumped = chunk.model_dump(mode="json")
    assert RetrievedChunk.model_validate(dumped) == chunk
    assert chunk.section_path == "Assessment"

    with pytest.raises(ValidationError):
        RetrievedChunk(
            chunk_id="",
            doc_id="doc-001",
            title="Title",
            source_name="Source",
            text="Text",
            similarity=0.5,
            rank=1,
        )
    with pytest.raises(ValidationError):
        RetrievedChunk(
            chunk_id="c1",
            doc_id="doc-001",
            title="Title",
            source_name="Source",
            text="",
            similarity=0.5,
            rank=1,
        )
    with pytest.raises(ValidationError):
        RetrievedChunk(
            chunk_id="c1",
            doc_id="doc-001",
            title="Title",
            source_name="Source",
            text="Text",
            similarity=0.5,
            rank=0,
        )
    with pytest.raises(ValidationError):
        RetrievedChunk(
            chunk_id="c1",
            doc_id="doc-001",
            title="Title",
            source_name="Source",
            text="Text",
            similarity=float("nan"),
            rank=1,
        )


def test_route_result_valid_found_and_not_found_round_trip() -> None:
    found = _found_route()
    not_found = _unfound_route()

    assert RouteResult.model_validate(found.model_dump(mode="json")) == found
    assert RouteResult.model_validate(not_found.model_dump(mode="json")) == not_found
    assert not_found.path_node_ids == []
    assert not_found.cost_min is None
    assert not_found.distance_km is None


def test_route_result_allows_zero_cost_single_node_path() -> None:
    route = RouteResult(
        found=True,
        path_node_ids=["node-origin"],
        cost_min=0.0,
        explored_nodes=1,
        runtime_ms=0.0,
    )

    assert route.found is True
    assert route.cost_min == 0.0


def test_route_result_rejects_inconsistent_found_state() -> None:
    with pytest.raises(ValidationError, match="path_node_ids"):
        RouteResult(found=True, cost_min=1.0, explored_nodes=1, runtime_ms=0.1)
    with pytest.raises(ValidationError, match="cost_min"):
        RouteResult(
            found=True,
            path_node_ids=["a", "b"],
            explored_nodes=1,
            runtime_ms=0.1,
        )
    with pytest.raises(ValidationError, match="empty path_node_ids"):
        RouteResult(
            found=False,
            path_node_ids=["a"],
            explored_nodes=1,
            runtime_ms=0.1,
        )
    with pytest.raises(ValidationError, match="must not include"):
        RouteResult(found=False, cost_min=2.0, explored_nodes=1, runtime_ms=0.1)
    with pytest.raises(ValidationError, match="must not include"):
        RouteResult(
            found=False,
            distance_km=3.0,
            explored_nodes=1,
            runtime_ms=0.1,
        )


def test_route_result_rejects_negative_metrics() -> None:
    with pytest.raises(ValidationError):
        RouteResult(
            found=True,
            path_node_ids=["a"],
            cost_min=-0.1,
            explored_nodes=1,
            runtime_ms=0.1,
        )
    with pytest.raises(ValidationError):
        RouteResult(
            found=True,
            path_node_ids=["a"],
            cost_min=1.0,
            distance_km=-0.1,
            explored_nodes=1,
            runtime_ms=0.1,
        )
    with pytest.raises(ValidationError):
        RouteResult(found=False, explored_nodes=-1, runtime_ms=0.1)
    with pytest.raises(ValidationError):
        RouteResult(found=False, explored_nodes=1, runtime_ms=-0.1)


def test_excluded_resource_requires_non_empty_id_and_reason() -> None:
    excluded = ExcludedResource(resource_id="amb-002", reason="status_busy")
    assert excluded.model_dump(mode="json") == {
        "resource_id": "amb-002",
        "reason": "status_busy",
    }
    with pytest.raises(ValidationError):
        ExcludedResource(resource_id="amb-002", reason="   ")
    with pytest.raises(ValidationError):
        ExcludedResource(resource_id="", reason="status_busy")


def test_ambulance_recommendation_valid_round_trip() -> None:
    recommendation = AmbulanceRecommendation(
        selected_ambulance_id="amb-001",
        selected_route=_found_route(),
        dijkstra_route=_unfound_route(),
        candidates=["amb-001"],
        excluded=[ExcludedResource(resource_id="amb-002", reason="status_busy")],
    )

    dumped = recommendation.model_dump(mode="json")
    assert AmbulanceRecommendation.model_validate(dumped) == recommendation
    assert dumped["selected_route"]["found"] is True
    assert dumped["excluded"][0]["reason"] == "status_busy"


def test_ambulance_recommendation_allows_no_selection() -> None:
    recommendation = AmbulanceRecommendation(
        excluded=[ExcludedResource(resource_id="amb-001", reason="no_route")]
    )

    assert recommendation.selected_ambulance_id is None
    assert recommendation.selected_route is None
    assert recommendation.candidates == []


def test_ambulance_recommendation_rejects_inconsistent_selection() -> None:
    with pytest.raises(ValidationError, match="selected_route requires"):
        AmbulanceRecommendation(selected_route=_found_route())
    with pytest.raises(ValidationError, match="must include a found route"):
        AmbulanceRecommendation(selected_ambulance_id="amb-001")
    with pytest.raises(ValidationError, match="must include a found route"):
        AmbulanceRecommendation(
            selected_ambulance_id="amb-001", selected_route=_unfound_route()
        )


def test_hospital_candidate_requires_found_route_and_valid_fields() -> None:
    candidate = _hospital_candidate()
    assert candidate.rank == 1
    assert candidate.route.found is True

    with pytest.raises(ValidationError, match="found route"):
        HospitalCandidate(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            rank=1,
            estimated_cost_min=5.0,
            route=_unfound_route(),
        )
    with pytest.raises(ValidationError):
        HospitalCandidate(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            rank=0,
            estimated_cost_min=5.0,
            route=_found_route(),
        )
    with pytest.raises(ValidationError):
        HospitalCandidate(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            rank=1,
            estimated_cost_min=-1.0,
            route=_found_route(),
        )


def test_hospital_recommendation_validates_rank_order_and_round_trip() -> None:
    recommendation = HospitalRecommendation(
        required_facilities=["er_basic"],
        ranked=[
            _hospital_candidate(rank=1),
            HospitalCandidate(
                hospital_id="hosp-002",
                name="Synthetic Second Hospital",
                rank=2,
                estimated_cost_min=11.0,
                route=_found_route(),
            ),
        ],
        excluded=[ExcludedResource(resource_id="hosp-003", reason="no_capacity")],
    )

    dumped = recommendation.model_dump(mode="json")
    assert HospitalRecommendation.model_validate(dumped) == recommendation
    assert [candidate["rank"] for candidate in dumped["ranked"]] == [1, 2]

    with pytest.raises(ValidationError, match="unique"):
        HospitalRecommendation(
            ranked=[_hospital_candidate(rank=1), _hospital_candidate(rank=1)]
        )
    with pytest.raises(ValidationError, match="ordered by rank"):
        HospitalRecommendation(
            ranked=[_hospital_candidate(rank=2), _hospital_candidate(rank=1)]
        )


def test_hospital_recommendation_empty_state_is_valid() -> None:
    recommendation = HospitalRecommendation()
    assert recommendation.ranked == []
    assert recommendation.excluded == []
    assert recommendation.required_facilities == []


def test_recommendation_draft_defaults_and_round_trip() -> None:
    draft = _draft()

    assert draft.requires_human_review is True
    assert draft.disclaimer == DEFAULT_DISCLAIMER
    dumped = draft.model_dump(mode="json")
    assert dumped["disclaimer"] == DEFAULT_DISCLAIMER
    assert dumped["requires_human_review"] is True
    assert RecommendationDraft.model_validate(dumped) == draft


def test_recommendation_draft_rejects_invalid_review_and_text_values() -> None:
    with pytest.raises(ValidationError, match="human review"):
        RecommendationDraft(
            summary="Synthetic summary",
            extracted_fields=PatientFields(),
            requires_human_review=False,
        )
    with pytest.raises(ValidationError):
        RecommendationDraft(summary="   ", extracted_fields=PatientFields())
    with pytest.raises(ValidationError):
        RecommendationDraft(
            summary="Synthetic summary",
            extracted_fields=PatientFields(),
            disclaimer=" ",
        )
    with pytest.raises(ValidationError):
        RecommendationDraft(
            summary="Synthetic summary",
            extracted_fields=PatientFields(),
            flags=[""],
        )


def test_recommendation_draft_allows_absent_tool_outputs() -> None:
    draft = RecommendationDraft(
        summary="Synthetic summary awaiting tool results.",
        extracted_fields=PatientFields(),
    )

    assert draft.sources == []
    assert draft.ambulance is None
    assert draft.hospitals is None
    assert draft.flags == []


def test_safety_result_defaults_and_blocked_invariant() -> None:
    result = SafetyResult()
    assert result.flags == []
    assert result.requires_review is True
    assert result.blocked is False
    assert result.rule_ids == []

    blocked = SafetyResult(
        blocked=True,
        flags=["missing_location"],
        rule_ids=["SR-05"],
    )
    assert blocked.blocked is True
    assert blocked.requires_review is True

    with pytest.raises(ValidationError, match="require human review"):
        SafetyResult(blocked=True, requires_review=False)
    with pytest.raises(ValidationError):
        SafetyResult(rule_ids=[""])


def test_audit_event_defaults_and_round_trip() -> None:
    event = AuditEvent(event_type="case_received", actor="system")

    assert event.audit_id is None
    assert event.case_id is None
    assert event.seq is None
    assert event.payload == {}
    assert event.correlation_id is None
    assert event.created_at is None

    full = AuditEvent(
        audit_id="audit-001",
        case_id="case-001",
        seq=1,
        event_type="case_received",
        actor="operator:op-demo",
        payload={"input_type": "text", "count": 1},
        correlation_id="corr-001",
        created_at=NOW,
    )
    dumped = full.model_dump(mode="json")
    assert dumped["created_at"].endswith("Z")
    assert AuditEvent.model_validate(dumped) == full


def test_audit_event_rejects_invalid_values() -> None:
    with pytest.raises(ValidationError):
        AuditEvent(event_type=" ", actor="system")
    with pytest.raises(ValidationError):
        AuditEvent(event_type="case_received", actor=" ")
    with pytest.raises(ValidationError):
        AuditEvent(case_id=" ", event_type="case_received", actor="system")
    with pytest.raises(ValidationError):
        AuditEvent(
            case_id="case-001",
            seq=0,
            event_type="case_received",
            actor="system",
        )
    with pytest.raises(ValidationError, match="timezone-aware UTC"):
        AuditEvent(
            event_type="case_received",
            actor="system",
            created_at=datetime(2026, 12, 24, 12, 0),
        )


def test_review_decision_model_round_trip_and_validation() -> None:
    review = ReviewDecisionModel(
        review_id="review-001",
        case_id="case-001",
        decision=ReviewDecision.APPROVED,
        reviewer="op-demo",
        notes="Reviewed synthetic draft.",
        decided_at=NOW,
    )

    dumped = review.model_dump(mode="json")
    assert dumped["decision"] == "approved"
    assert dumped["decided_at"].endswith("Z")
    assert ReviewDecisionModel.model_validate(dumped) == review

    optional_ids = ReviewDecisionModel(
        case_id="case-001",
        decision=ReviewDecision.REJECTED,
        reviewer="op-demo",
    )
    assert optional_ids.review_id is None
    assert optional_ids.decided_at is None
    assert optional_ids.notes is None

    with pytest.raises(ValidationError):
        ReviewDecisionModel(case_id="case-001", decision="maybe", reviewer="op-demo")
    with pytest.raises(ValidationError):
        ReviewDecisionModel(
            case_id="case-001", decision=ReviewDecision.APPROVED, reviewer=" "
        )
    with pytest.raises(ValidationError):
        ReviewDecisionModel(
            review_id=" ",
            case_id="case-001",
            decision=ReviewDecision.APPROVED,
            reviewer="op-demo",
        )


def test_extraction_result_round_trip_and_validation() -> None:
    result = ExtractionResult(
        fields=PatientFields(reported_symptoms=["chest_pain"]),
        raw_output={"model": "fake-extractor", "text": "synthetic"},
        errors=["llm_unavailable"],
    )

    dumped = result.model_dump(mode="json")
    assert ExtractionResult.model_validate(dumped) == result
    assert result.fields.missing_fields == [
        "location",
        "age_years",
        "consciousness",
        "breathing",
    ]

    with pytest.raises(ValidationError):
        ExtractionResult(fields=PatientFields(), errors=[""])


def test_orchestration_result_status_restriction_and_round_trip() -> None:
    pending = OrchestrationResult(
        case_id="case-001",
        draft=_draft(),
        safety=SafetyResult(flags=["requires_review"], rule_ids=["SR-21"]),
        status=CaseStatus.PENDING_REVIEW,
        audit_events=[AuditEvent(event_type="recommendation_created", actor="agent")],
    )
    failed = OrchestrationResult(
        case_id="case-001",
        draft=_draft(),
        safety=SafetyResult(blocked=True, rule_ids=["SR-21"]),
        status=CaseStatus.FAILED,
    )

    assert pending.status is CaseStatus.PENDING_REVIEW
    assert failed.status is CaseStatus.FAILED
    assert (
        OrchestrationResult.model_validate(pending.model_dump(mode="json")) == pending
    )

    for invalid_status in (
        CaseStatus.RECEIVED,
        CaseStatus.PROCESSING,
        CaseStatus.APPROVED,
        CaseStatus.REJECTED,
    ):
        with pytest.raises(ValidationError, match="pending_review or failed"):
            OrchestrationResult(
                case_id="case-001",
                draft=_draft(),
                safety=SafetyResult(),
                status=invalid_status,
            )


def test_ambulance_info_round_trip_and_validation() -> None:
    ambulance = AmbulanceInfo(
        ambulance_id="amb-001",
        call_sign="AMB-001",
        status=AmbulanceStatus.AVAILABLE,
        node_id="node-origin",
        vehicle_type=VehicleType.ADVANCED,
        crew_count=3,
        speed_kmph=42.5,
        equipment=["oxygen", "defibrillator"],
        fuel_pct=80,
    )

    dumped = ambulance.model_dump(mode="json")
    assert dumped["status"] == "available"
    assert dumped["vehicle_type"] == "advanced"
    assert AmbulanceInfo.model_validate(dumped) == ambulance

    with pytest.raises(ValidationError):
        AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="AMB-001",
            status="out_of_service",
            node_id="node-origin",
            vehicle_type="advanced",
            crew_count=3,
            speed_kmph=42.5,
        )
    with pytest.raises(ValidationError):
        AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="AMB-001",
            status="available",
            node_id="node-origin",
            vehicle_type="flying",
            crew_count=3,
            speed_kmph=42.5,
        )
    with pytest.raises(ValidationError):
        AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="AMB-001",
            status="available",
            node_id="node-origin",
            vehicle_type="basic",
            crew_count=-1,
            speed_kmph=42.5,
        )
    with pytest.raises(ValidationError):
        AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="AMB-001",
            status="available",
            node_id="node-origin",
            vehicle_type="basic",
            crew_count=1,
            speed_kmph=0.0,
        )
    with pytest.raises(ValidationError):
        AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="AMB-001",
            status="available",
            node_id="node-origin",
            vehicle_type="basic",
            crew_count=1,
            speed_kmph=40.0,
            fuel_pct=101,
        )


def test_hospital_info_round_trip_and_validation() -> None:
    hospital = HospitalInfo(
        hospital_id="hosp-001",
        name="Synthetic General Hospital",
        node_id="node-hospital",
        ed_active=True,
        capacity=12,
        ed_beds_free=5,
        status=HospitalStatus.OPEN,
        facilities={"er_basic": True, "cardiac_care": False},
        latitude=23.8069,
        longitude=90.3687,
        notes="Synthetic fixture only.",
    )

    dumped = hospital.model_dump(mode="json")
    assert dumped["status"] == "open"
    assert dumped["facilities"]["er_basic"] is True
    assert HospitalInfo.model_validate(dumped) == hospital

    with pytest.raises(ValidationError, match="ed_beds_free"):
        HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="node-hospital",
            ed_active=True,
            capacity=12,
            ed_beds_free=13,
            status=HospitalStatus.OPEN,
        )
    with pytest.raises(ValidationError):
        HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="node-hospital",
            ed_active=True,
            capacity=12,
            ed_beds_free=5,
            status="out_of_service",
        )
    with pytest.raises(ValidationError):
        HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="node-hospital",
            ed_active=True,
            capacity=12,
            ed_beds_free=5,
            status=HospitalStatus.OPEN,
            latitude=91.0,
        )
    with pytest.raises(ValidationError):
        HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="node-hospital",
            ed_active=True,
            capacity=12,
            ed_beds_free=5,
            status=HospitalStatus.OPEN,
            longitude=-181.0,
        )
    with pytest.raises(ValidationError):
        HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="node-hospital",
            ed_active=True,
            capacity=12,
            ed_beds_free=5,
            status=HospitalStatus.OPEN,
            facilities={" ": True},
        )


def test_recommendation_persistence_model_round_trip_and_validation() -> None:
    recommendation = Recommendation(
        recommendation_id="rec-001",
        case_id="case-001",
        status=RecommendationStatus.PENDING_REVIEW,
        summary="Synthetic draft awaiting operator review.",
        selected_ambulance_id="amb-001",
        selected_hospital_id="hosp-001",
        reasons=["nearest eligible ambulance"],
        flags=["requires_review"],
        model_info={"provider": "fake", "mode": "template"},
        created_at=NOW,
        updated_at=NOW,
    )

    dumped = recommendation.model_dump(mode="json")
    assert dumped["status"] == "pending_review"
    assert Recommendation.model_validate(dumped) == recommendation

    with pytest.raises(ValidationError):
        Recommendation(
            recommendation_id="rec-001",
            case_id="case-001",
            status="unknown",
            summary="Synthetic summary.",
            created_at=NOW,
            updated_at=NOW,
        )
    with pytest.raises(ValidationError, match="updated_at"):
        Recommendation(
            recommendation_id="rec-001",
            case_id="case-001",
            status=RecommendationStatus.DRAFT,
            summary="Synthetic summary.",
            created_at=NOW,
            updated_at=NOW - timedelta(seconds=1),
        )
    with pytest.raises(ValidationError):
        Recommendation(
            recommendation_id="rec-001",
            case_id="case-001",
            status=RecommendationStatus.DRAFT,
            summary=" ",
            created_at=NOW,
            updated_at=NOW,
        )
    with pytest.raises(ValidationError):
        Recommendation(
            recommendation_id="rec-001",
            case_id="case-001",
            status=RecommendationStatus.DRAFT,
            summary="Synthetic summary.",
            reasons=[""],
            created_at=NOW,
            updated_at=NOW,
        )


_EXCEPTION_CASES: list[tuple[type[TriageError], str]] = [
    (TriageError, "internal_error"),
    (TriageValidationError, "validation_error"),
    (NotFoundError, "not_found"),
    (ConflictError, "conflict"),
    (PayloadTooLargeError, "too_large"),
    (UnsupportedMediaTypeError, "unsupported_media_type"),
    (ServiceUnavailableError, "service_unavailable"),
    (InternalError, "internal_error"),
]


@pytest.mark.parametrize(("exception_type", "expected_code"), _EXCEPTION_CASES)
def test_domain_exceptions_expose_code_and_safe_defaults(
    exception_type: type[TriageError], expected_code: str
) -> None:
    error = exception_type()

    assert isinstance(error, TriageError)
    assert isinstance(error, Exception)
    assert error.code == expected_code
    assert error.message == exception_type.default_message
    assert str(error) == exception_type.default_message
    assert error.details == []
    assert error.to_dict() == {
        "code": expected_code,
        "message": exception_type.default_message,
        "details": [],
    }


def test_domain_exception_custom_message_and_details_are_copied() -> None:
    details = [{"field": "text", "reason": "must not be empty"}]
    error = TriageValidationError("  Text is invalid.  ", details=details)
    details[0]["reason"] = "mutated after creation"

    assert error.message == "Text is invalid."
    assert error.to_dict() == {
        "code": "validation_error",
        "message": "Text is invalid.",
        "details": [{"field": "text", "reason": "must not be empty"}],
    }

    response_payload = error.to_dict()
    response_payload["details"][0]["reason"] = "mutated response"
    assert error.details[0]["reason"] == "must not be empty"


def test_domain_exception_blank_message_falls_back_to_safe_default() -> None:
    assert NotFoundError("   ").message == "Resource not found."
    assert ConflictError(None).message == "Operation conflicts with the current state."
