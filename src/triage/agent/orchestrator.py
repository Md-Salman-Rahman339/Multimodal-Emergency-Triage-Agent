"""Bounded deterministic orchestrator matching ``triage.core.protocols.Orchestrator``.

Follows ``docs/13_AI_AGENT_DESIGN.md`` and ``docs/INTERFACE_AGREEMENT.md`` section 6:
- Control flow is fixed in Python; the LLM never chooses tools, routes, resource
  availability, hospital eligibility, safety outcomes, or approval state.
- **Deliberate safety limitation:** Free-form LLM explanation composition is
  disabled completely. Because arbitrary free text in English, Bangla, and
  Banglish cannot be reliably verified against clinical diagnoses, treatment
  advice, fabricated resource IDs, or review-bypass statements, the final
  summary is always built exclusively by ``compose_template_summary`` from
  validated structured tool results and retrieved citations, even if an
  ``llm_client`` is injected.
- Always returns ``CaseStatus.PENDING_REVIEW`` with ``requires_human_review=True``
  and ``safety.requires_review=True``; never approves or rejects.
- **Audit-before-persist ordering & atomicity limitation:** Every audit event
  (including ``asr_completed``, ``fields_extracted``, and
  ``recommendation_created``) is appended *before* the corresponding case or
  recommendation mutation is persisted so a failing audit write can never leave
  an unaudited recommendation or ``pending_review`` transition. Because Member
  1's SQLite repositories commit in separate transactions, true single-transaction
  atomicity requires a combined transactional helper in
  ``src/triage/storage/repository.py``.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from triage.agent.schemas import (
    AmbulanceServiceProtocol,
    ASRAdapterProtocol,
    AuditStoreProtocol,
    CaseStoreProtocol,
    ExtractorProtocol,
    HospitalServiceProtocol,
    LLMClientProtocol,
    RecommendationStoreProtocol,
    RetrieveProtocolsOutput,
    RouteComparatorProtocol,
    SafetyValidatorProtocol,
    ToolName,
)
from triage.agent.tools import (
    ToolRegistry,
    make_comparison_route_tool,
    make_extract_fields_tool,
    make_find_ambulances_tool,
    make_recommend_hospitals_tool,
    make_record_audit_tool,
    make_retrieve_protocols_tool,
    make_transcribe_audio_tool,
    make_validate_safety_tool,
)
from triage.core.enums import (
    CaseStatus,
    ExtractionMethod,
    InputType,
    RecommendationStatus,
)
from triage.core.exceptions import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    TriageValidationError,
)
from triage.core.models import (
    DEFAULT_DISCLAIMER,
    AmbulanceInfo,
    AmbulanceRecommendation,
    AuditEvent,
    CaseRecord,
    HospitalInfo,
    HospitalRecommendation,
    OrchestrationResult,
    PatientFields,
    Recommendation,
    RecommendationDraft,
    RetrievedChunk,
    SafetyResult,
    TranscriptResult,
)
from triage.rag.retriever import Retriever, build_retrieval_query
from triage.safety.escalation import evaluate_escalation
from triage.safety.review import GuardedAuditRepository, redact_audit_payload
from triage.safety.rules import (
    DeterministicSafetyValidator,
    compose_template_summary,
    derive_required_facilities,
    load_graph_node_ids,
)

_TERMINAL_STATUSES = frozenset(
    {CaseStatus.APPROVED, CaseStatus.REJECTED, CaseStatus.FAILED}
)
_RECOMPUTABLE_STATUSES = frozenset({CaseStatus.PROCESSING, CaseStatus.PENDING_REVIEW})


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _dedupe_flags(flags: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in flags:
        cleaned = raw.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return ordered


def _apply_location_aliases(
    fields: PatientFields, location_aliases: Mapping[str, str] | None
) -> PatientFields:
    """Resolve ``location_text`` to ``location_node_id`` via exact normalized map."""
    if (
        fields.location_node_id is not None
        or fields.location_text is None
        or not location_aliases
    ):
        return fields
    normalized_lookup = {
        " ".join(key.strip().lower().split()): val.strip()
        for key, val in location_aliases.items()
        if key.strip() and val.strip()
    }
    candidate_key = " ".join(fields.location_text.strip().lower().split())
    resolved = normalized_lookup.get(candidate_key)
    if resolved is None:
        return fields
    data = fields.model_dump()
    data["location_node_id"] = resolved
    data.pop("missing_fields", None)
    return PatientFields.model_validate(data)


def _collect_allowed_resource_ids(
    *,
    ambulance: AmbulanceRecommendation | None,
    hospitals: HospitalRecommendation | None,
) -> set[str]:
    ids: set[str] = set()
    if ambulance is not None:
        if ambulance.selected_ambulance_id is not None:
            ids.add(ambulance.selected_ambulance_id)
        ids.update(ambulance.candidates)
        ids.update(item.resource_id for item in ambulance.excluded)
    if hospitals is not None:
        ids.update(cand.hospital_id for cand in hospitals.ranked)
        ids.update(item.resource_id for item in hospitals.excluded)
    return ids


class TriageOrchestrator:
    """Bounded Python-controlled orchestrator implementing the Orchestrator protocol."""

    def __init__(
        self,
        *,
        extractor: ExtractorProtocol,
        retriever: Retriever,
        ambulance_service: AmbulanceServiceProtocol,
        hospital_service: HospitalServiceProtocol,
        asr_adapter: ASRAdapterProtocol | None = None,
        route_comparator: RouteComparatorProtocol | None = None,
        safety_validator: SafetyValidatorProtocol | None = None,
        llm_client: LLMClientProtocol | None = None,
        case_repo: CaseStoreProtocol | None = None,
        audit_repo: AuditStoreProtocol | None = None,
        recommendation_repo: RecommendationStoreProtocol | None = None,
        location_aliases: Mapping[str, str] | None = None,
        valid_graph_node_ids: Collection[str] | None = None,
        ambulance_catalog: Mapping[str, AmbulanceInfo] | None = None,
        hospital_catalog: Mapping[str, HospitalInfo] | None = None,
        max_audio_seconds: int = 120,
        escalation_confidence_threshold: float | None = None,
        top_k: int = 4,
        allow_llm_explanation: bool = False,
        tool_timeout_sec: float | None = None,
    ) -> None:
        if not 1 <= top_k <= 10:
            raise TriageValidationError("top_k must be between 1 and 10")
        self._case_repo = case_repo
        self._audit_repo: AuditStoreProtocol | None = (
            audit_repo
            if audit_repo is None or isinstance(audit_repo, GuardedAuditRepository)
            else GuardedAuditRepository(audit_repo)
        )
        self._recommendation_repo = recommendation_repo
        self._location_aliases = dict(location_aliases) if location_aliases else None
        self._valid_graph_node_ids: frozenset[str] = (
            frozenset(valid_graph_node_ids)
            if valid_graph_node_ids is not None
            else load_graph_node_ids()
        )
        self._escalation_confidence_threshold = escalation_confidence_threshold
        self._top_k = top_k
        # Deliberate safety limitation: free-form LLM explanation composition is
        # disabled even when llm_client or allow_llm_explanation=True is passed.
        self._llm_explanation_requested = bool(allow_llm_explanation)
        self._llm_client = llm_client
        self._safety_validator: SafetyValidatorProtocol = (
            safety_validator
            or DeterministicSafetyValidator(
                valid_graph_node_ids=self._valid_graph_node_ids,
                ambulance_catalog=ambulance_catalog,
                hospital_catalog=hospital_catalog,
                location_aliases=location_aliases,
                max_audio_seconds=max_audio_seconds,
                escalation_confidence_threshold=escalation_confidence_threshold,
            )
        )

        self._registry = ToolRegistry(
            audit_repo=self._audit_repo, default_timeout_sec=tool_timeout_sec
        )
        if asr_adapter is not None:
            self._registry.register(make_transcribe_audio_tool(asr_adapter))
        self._registry.register(make_extract_fields_tool(extractor))
        self._registry.register(make_retrieve_protocols_tool(retriever))
        self._registry.register(make_find_ambulances_tool(ambulance_service))
        if route_comparator is not None:
            self._registry.register(make_comparison_route_tool(route_comparator))
        self._registry.register(make_recommend_hospitals_tool(hospital_service))
        self._registry.register(make_validate_safety_tool(self._safety_validator))
        if self._audit_repo is not None:
            self._registry.register(make_record_audit_tool(self._audit_repo))

    @property
    def registry(self) -> ToolRegistry:
        """Expose the allowlisted tool registry for inspection and telemetry."""
        return self._registry

    def _emit_audit(
        self,
        events: list[AuditEvent],
        *,
        case_id: str,
        event_type: str,
        actor: str,
        payload: dict[str, Any],
        correlation_id: str,
    ) -> None:
        event = AuditEvent(
            case_id=case_id,
            event_type=event_type,
            actor=actor,
            payload=redact_audit_payload(payload),
            correlation_id=correlation_id,
            created_at=_utc_now(),
        )
        if self._audit_repo is not None:
            audit_id = self._audit_repo.append(event)
            event = event.model_copy(update={"audit_id": audit_id})
        events.append(event)

    def _compose_summary(
        self,
        *,
        fields: PatientFields,
        sources: Sequence[RetrievedChunk],
        ambulance: AmbulanceRecommendation | None,
        hospitals: HospitalRecommendation | None,
        flags: list[str],
    ) -> tuple[str, dict[str, Any]]:
        """Always compose deterministically via template; LLM free text is disabled."""
        model_info: dict[str, Any] = {"composition_mode": "template"}
        if self._llm_explanation_requested:
            flags.append("llm_explanation_disabled")
            model_info["llm_explanation_disabled"] = True
        template_summary = compose_template_summary(
            fields=fields,
            sources=sources,
            ambulance=ambulance,
            hospitals=hospitals,
            flags=_dedupe_flags(flags),
            valid_graph_node_ids=self._valid_graph_node_ids,
            tool_ambulance=ambulance,
            tool_hospitals=hospitals,
            retrieved_chunks=sources,
        )
        return template_summary, model_info

    def _run_downstream(
        self,
        *,
        case_id: str,
        fields: PatientFields,
        snippet_text: str | None,
        flags: list[str],
        events: list[AuditEvent],
        transition_to_pending: bool,
        correlation_id: str,
        asr_status: str | None = None,
        asr_duration_sec: float | None = None,
        asr_confidence: float | None = None,
    ) -> OrchestrationResult:
        # Step 4: retrieve_protocols (real M3 Retriever via allowlisted ToolRegistry)
        query = build_retrieval_query(fields, transcript_snippet=snippet_text)
        retrieval_res = self._registry.run(
            ToolName.RETRIEVE_PROTOCOLS,
            {"query": query, "top_k": self._top_k},
            case_id=case_id,
            correlation_id=correlation_id,
        )
        if retrieval_res.ok and isinstance(
            retrieval_res.output, RetrieveProtocolsOutput
        ):
            sources: list[RetrievedChunk] = list(retrieval_res.output.chunks)
        else:
            sources = []
            flags.append("retrieval_failed")
            if self._audit_repo is None:
                self._emit_audit(
                    events,
                    case_id=case_id,
                    event_type="error",
                    actor="agent",
                    payload={
                        "stage": "retrieve_protocols",
                        "error_code": retrieval_res.error_code or "retrieval_failed",
                    },
                    correlation_id=correlation_id,
                )
        if not sources:
            flags.append("no_sources")
        self._emit_audit(
            events,
            case_id=case_id,
            event_type="protocols_retrieved",
            actor="agent",
            payload={
                "count": len(sources),
                "chunk_ids": [chunk.chunk_id for chunk in sources],
                "doc_ids": sorted({chunk.doc_id for chunk in sources}),
            },
            correlation_id=correlation_id,
        )

        # Step 5: deterministic routing and filtering when node is valid (SR-05)
        ambulance: AmbulanceRecommendation | None = None
        hospitals: HospitalRecommendation | None = None
        node_missing_or_unknown = (
            fields.location_node_id is None
            or fields.location_node_id not in self._valid_graph_node_ids
        )
        if node_missing_or_unknown:
            flags.append("missing_location")
        else:
            assert fields.location_node_id is not None
            amb_res = self._registry.run(
                ToolName.FIND_AVAILABLE_AMBULANCES,
                {"origin_node_id": fields.location_node_id},
                case_id=case_id,
                correlation_id=correlation_id,
            )
            if amb_res.ok and isinstance(amb_res.output, AmbulanceRecommendation):
                ambulance = amb_res.output
                self._emit_audit(
                    events,
                    case_id=case_id,
                    event_type="resources_filtered",
                    actor="agent",
                    payload={
                        "resource_type": "ambulance",
                        "candidate_count": len(ambulance.candidates),
                        "excluded_count": len(ambulance.excluded),
                        "selected_id": ambulance.selected_ambulance_id,
                    },
                    correlation_id=correlation_id,
                )
                self._emit_audit(
                    events,
                    case_id=case_id,
                    event_type="route_computed",
                    actor="agent",
                    payload={
                        "resource_type": "ambulance",
                        "origin_node_id": fields.location_node_id,
                        "found": (
                            ambulance.selected_route.found
                            if ambulance.selected_route is not None
                            else False
                        ),
                        "cost_min": (
                            ambulance.selected_route.cost_min
                            if ambulance.selected_route is not None
                            else None
                        ),
                    },
                    correlation_id=correlation_id,
                )
                if ambulance.selected_ambulance_id is None:
                    flags.append("no_eligible_ambulance")
            else:
                flags.append("ambulance_tool_failed")
                if self._audit_repo is None:
                    self._emit_audit(
                        events,
                        case_id=case_id,
                        event_type="error",
                        actor="agent",
                        payload={
                            "stage": "find_available_ambulances",
                            "error_code": amb_res.error_code or "tool_error",
                        },
                        correlation_id=correlation_id,
                    )

            required_facilities = sorted(derive_required_facilities(fields))
            hosp_res = self._registry.run(
                ToolName.RECOMMEND_HOSPITALS,
                {
                    "origin_node_id": fields.location_node_id,
                    "required_facilities": required_facilities,
                },
                case_id=case_id,
                correlation_id=correlation_id,
            )
            if hosp_res.ok and isinstance(hosp_res.output, HospitalRecommendation):
                hospitals = hosp_res.output
                self._emit_audit(
                    events,
                    case_id=case_id,
                    event_type="resources_filtered",
                    actor="agent",
                    payload={
                        "resource_type": "hospital",
                        "required_facilities": required_facilities,
                        "ranked_count": len(hospitals.ranked),
                        "excluded_count": len(hospitals.excluded),
                    },
                    correlation_id=correlation_id,
                )
                if not hospitals.ranked:
                    flags.append("no_eligible_hospital")
            else:
                flags.append("hospital_tool_failed")
                if self._audit_repo is None:
                    self._emit_audit(
                        events,
                        case_id=case_id,
                        event_type="error",
                        actor="agent",
                        payload={
                            "stage": "recommend_hospitals",
                            "error_code": hosp_res.error_code or "tool_error",
                        },
                        correlation_id=correlation_id,
                    )

        # Step 6: compose draft strictly via deterministic template
        summary, model_info = self._compose_summary(
            fields=fields,
            sources=sources,
            ambulance=ambulance,
            hospitals=hospitals,
            flags=flags,
        )
        initial_draft = RecommendationDraft(
            summary=summary,
            extracted_fields=fields,
            sources=sources,
            ambulance=ambulance,
            hospitals=hospitals,
            flags=_dedupe_flags(flags),
            requires_human_review=True,
            disclaimer=DEFAULT_DISCLAIMER,
        )

        # Step 7: validate_safety (fail closed and unconditionally require review)
        retrieved_ids = sorted({chunk.chunk_id for chunk in sources})
        tool_resource_ids = sorted(
            _collect_allowed_resource_ids(ambulance=ambulance, hospitals=hospitals)
        )
        safety_args: dict[str, Any] = {
            "draft": initial_draft,
            "retrieved_ids": retrieved_ids,
            "tool_resource_ids": tool_resource_ids,
            "retrieved_chunks": sources,
            "valid_graph_node_ids": sorted(self._valid_graph_node_ids),
        }
        if ambulance is not None:
            safety_args["tool_ambulance"] = ambulance
        if hospitals is not None:
            safety_args["tool_hospitals"] = hospitals
        if snippet_text is not None:
            safety_args["source_text"] = snippet_text
        if asr_status is not None:
            safety_args["asr_status"] = asr_status
        if asr_duration_sec is not None:
            safety_args["asr_duration_sec"] = asr_duration_sec
        if asr_confidence is not None:
            safety_args["asr_confidence"] = asr_confidence

        safety_res = self._registry.run(
            ToolName.VALIDATE_SAFETY,
            safety_args,
            case_id=case_id,
            correlation_id=correlation_id,
        )
        if safety_res.ok and isinstance(safety_res.output, SafetyResult):
            safety = safety_res.output
            if not safety.requires_review:
                safety = safety.model_copy(
                    update={
                        "requires_review": True,
                        "flags": _dedupe_flags(
                            [*safety.flags, "safety_review_enforced"]
                        ),
                        "rule_ids": _dedupe_flags([*safety.rule_ids, "SR-21"]),
                    }
                )
        else:
            safety = SafetyResult(
                flags=["safety_validator_failed"],
                requires_review=True,
                blocked=True,
                rule_ids=["SR-21", "SR-FAIL-CLOSED"],
            )
            if self._audit_repo is None:
                self._emit_audit(
                    events,
                    case_id=case_id,
                    event_type="error",
                    actor="agent",
                    payload={
                        "stage": "validate_safety",
                        "error_code": safety_res.error_code
                        or "safety_validator_failed",
                    },
                    correlation_id=correlation_id,
                )

        merged_flags = _dedupe_flags([*initial_draft.flags, *safety.flags])
        escalation = evaluate_escalation(
            fields,
            safety=safety,
            ambulance=ambulance,
            hospitals=hospitals,
            sources=sources,
            asr_status=asr_status,
            asr_confidence=asr_confidence,
            confidence_threshold=self._escalation_confidence_threshold,
            flags=merged_flags,
        )
        summary_ambulance = ambulance
        summary_hospitals = hospitals
        summary_sources: Sequence[RetrievedChunk] = sources
        if safety.blocked:
            flag_set = set(merged_flags)
            rule_set = set(safety.rule_ids)
            unverified_both = (
                "unverified_resource" in flag_set
                and "SR-11" not in rule_set
                and "SR-13" not in rule_set
            )
            if (
                flag_set
                & {
                    "llm_unverified_value",
                    "ineligible_ambulance_selected",
                    "unreachable_resource_selected",
                    "ineligible_substitution",
                }
                or ("unverified_resource" in flag_set and "SR-11" in rule_set)
                or unverified_both
            ):
                summary_ambulance = None
            if (
                flag_set
                & {
                    "llm_unverified_value",
                    "ineligible_hospital_selected",
                    "unreachable_resource_selected",
                    "ineligible_substitution",
                    "nondeterministic_required_facilities",
                }
                or ("unverified_resource" in flag_set and "SR-13" in rule_set)
                or unverified_both
            ):
                summary_hospitals = None
            if flag_set & {"invalid_citation", "unapproved_free_text"}:
                summary_sources = []

        final_summary = compose_template_summary(
            fields=fields,
            sources=summary_sources,
            ambulance=summary_ambulance,
            hospitals=summary_hospitals,
            flags=merged_flags,
            valid_graph_node_ids=self._valid_graph_node_ids,
            tool_ambulance=summary_ambulance,
            tool_hospitals=summary_hospitals,
            retrieved_chunks=summary_sources,
        )
        final_draft = initial_draft.model_copy(
            update={"summary": final_summary, "flags": merged_flags}
        )
        self._emit_audit(
            events,
            case_id=case_id,
            event_type="safety_validated",
            actor="agent",
            payload={
                "requires_review": safety.requires_review,
                "blocked": safety.blocked,
                "flag_count": len(merged_flags),
                "rule_ids": list(safety.rule_ids),
                "escalation_priority": escalation.priority.value,
                "escalation_reason_count": len(escalation.reasons),
            },
            correlation_id=correlation_id,
        )

        # Step 8: emit recommendation_created BEFORE persisting recommendation or
        # pending_review status so a failing audit write can never leave an
        # unaudited recommendation or pending_review transition. (True single-
        # transaction atomicity across audit_logs, recommendations, and
        # emergency_cases requires a transactional helper in M1's storage layer.)
        recommendation_id = str(uuid4())
        now = _utc_now()
        recommendation: Recommendation | None = None
        if self._recommendation_repo is not None:
            selected_hosp_id = (
                hospitals.ranked[0].hospital_id
                if hospitals is not None and hospitals.ranked
                else None
            )
            selected_amb_id = (
                ambulance.selected_ambulance_id if ambulance is not None else None
            )
            recommendation = Recommendation(
                recommendation_id=recommendation_id,
                case_id=case_id,
                status=RecommendationStatus.PENDING_REVIEW,
                summary=final_draft.summary,
                selected_ambulance_id=selected_amb_id,
                selected_hospital_id=selected_hosp_id,
                reasons=list(safety.rule_ids),
                flags=merged_flags,
                model_info={
                    **model_info,
                    "escalation_priority": escalation.priority.value,
                },
                created_at=now,
                updated_at=now,
            )

        self._emit_audit(
            events,
            case_id=case_id,
            event_type="recommendation_created",
            actor="agent",
            payload={
                "recommendation_id": recommendation_id,
                "status": RecommendationStatus.PENDING_REVIEW.value,
                "requires_human_review": True,
                "composition_mode": model_info.get("composition_mode", "template"),
            },
            correlation_id=correlation_id,
        )

        if recommendation is not None and self._recommendation_repo is not None:
            self._recommendation_repo.save(recommendation)
        if transition_to_pending and self._case_repo is not None:
            self._case_repo.set_status(case_id, CaseStatus.PENDING_REVIEW)

        all_events = (
            self._audit_repo.list_for_case(case_id)
            if self._audit_repo is not None
            else events
        )
        return OrchestrationResult(
            case_id=case_id,
            draft=final_draft,
            safety=safety,
            audit_events=all_events,
            status=CaseStatus.PENDING_REVIEW,
        )

    def _validate_process_entry(self, case: CaseRecord) -> None:
        """Fail fast before any save or audit write when case status is invalid."""
        if case.status is not CaseStatus.RECEIVED:
            raise ConflictError(
                f"Case '{case.case_id}' is {case.status.value}; "
                "only received cases can be processed"
            )
        if self._case_repo is not None:
            stored = self._case_repo.get(case.case_id)
            if stored is None:
                raise NotFoundError(f"Case '{case.case_id}' not found")
            if stored.status is not CaseStatus.RECEIVED:
                raise ConflictError(
                    f"Case '{case.case_id}' is {stored.status.value}; "
                    "only received cases can be processed"
                )

    def process(self, case: CaseRecord) -> OrchestrationResult:
        """Execute the fixed deterministic pipeline for a newly received case."""
        self._validate_process_entry(case)
        correlation_id = str(uuid4())
        events: list[AuditEvent] = []
        flags: list[str] = []

        # Step 1: case_received + transition to processing
        self._emit_audit(
            events,
            case_id=case.case_id,
            event_type="case_received",
            actor="system",
            payload={"input_type": case.input_type.value},
            correlation_id=correlation_id,
        )
        if self._case_repo is not None:
            self._case_repo.set_status(case.case_id, CaseStatus.PROCESSING)

        # Step 2: optional transcribe_audio for audio inputs
        text_for_extraction: str | None = case.raw_text
        asr_status: str | None = None
        asr_duration_sec: float | None = None
        asr_confidence: float | None = None
        if case.input_type is InputType.AUDIO:
            if not case.audio_ref:
                flags.append("asr_failed")
                asr_status = "error"
                self._emit_audit(
                    events,
                    case_id=case.case_id,
                    event_type="error",
                    actor="agent",
                    payload={
                        "stage": "transcribe_audio",
                        "error_code": "missing_audio",
                    },
                    correlation_id=correlation_id,
                )
            else:
                asr_res = self._registry.run(
                    ToolName.TRANSCRIBE_AUDIO,
                    {"audio_ref": case.audio_ref, "language": "bn"},
                    case_id=case.case_id,
                    correlation_id=correlation_id,
                )
                if asr_res.ok and isinstance(asr_res.output, TranscriptResult):
                    transcript = asr_res.output
                    asr_status = transcript.status
                    asr_duration_sec = transcript.duration_sec
                    asr_confidence = transcript.language_probability
                    text_for_extraction = transcript.text.strip() or None
                    if transcript.status != "ok" or text_for_extraction is None:
                        flags.append("asr_empty_or_error")
                    self._emit_audit(
                        events,
                        case_id=case.case_id,
                        event_type="asr_completed",
                        actor="agent",
                        payload={
                            "model_name": transcript.model_name,
                            "language": transcript.language,
                            "duration_sec": transcript.duration_sec,
                            "status": transcript.status,
                        },
                        correlation_id=correlation_id,
                    )
                    if self._case_repo is not None:
                        self._case_repo.save_transcript(
                            case.case_id,
                            transcript.text,
                            {
                                "model_name": transcript.model_name,
                                "language": transcript.language,
                                "duration_sec": transcript.duration_sec,
                                "runtime_ms": transcript.runtime_ms,
                                "status": transcript.status,
                            },
                        )
                else:
                    flags.append("asr_failed")
                    asr_status = "error"
                    if self._audit_repo is None:
                        self._emit_audit(
                            events,
                            case_id=case.case_id,
                            event_type="error",
                            actor="agent",
                            payload={
                                "stage": "transcribe_audio",
                                "error_code": asr_res.error_code or "asr_failed",
                            },
                            correlation_id=correlation_id,
                        )

        # Step 3: extract_fields
        fields = self._extract_and_persist_fields(
            case_id=case.case_id,
            text=text_for_extraction,
            flags=flags,
            events=events,
            correlation_id=correlation_id,
        )

        return self._run_downstream(
            case_id=case.case_id,
            fields=fields,
            snippet_text=text_for_extraction,
            flags=flags,
            events=events,
            transition_to_pending=True,
            correlation_id=correlation_id,
            asr_status=asr_status,
            asr_duration_sec=asr_duration_sec,
            asr_confidence=asr_confidence,
        )

    def _extract_and_persist_fields(
        self,
        *,
        case_id: str,
        text: str | None,
        flags: list[str],
        events: list[AuditEvent],
        correlation_id: str,
    ) -> PatientFields:
        cleaned = text.strip() if text is not None else ""
        if not cleaned:
            flags.append("extraction_empty_input")
            fields = PatientFields()
        else:
            ext_res = self._registry.run(
                ToolName.EXTRACT_FIELDS,
                {"text": cleaned},
                case_id=case_id,
                correlation_id=correlation_id,
            )
            if ext_res.ok and isinstance(ext_res.output, PatientFields):
                fields = _apply_location_aliases(ext_res.output, self._location_aliases)
            else:
                flags.extend(["extraction_failed", "extraction_invalid"])
                fields = PatientFields()
                if self._audit_repo is None:
                    self._emit_audit(
                        events,
                        case_id=case_id,
                        event_type="error",
                        actor="agent",
                        payload={
                            "stage": "extract_fields",
                            "error_code": ext_res.error_code or "extraction_failed",
                        },
                        correlation_id=correlation_id,
                    )

        self._emit_audit(
            events,
            case_id=case_id,
            event_type="fields_extracted",
            actor="agent",
            payload={
                "extraction_method": fields.extraction_method.value,
                "missing_fields": list(fields.missing_fields),
                "symptom_count": len(fields.reported_symptoms),
                "has_location_node": fields.location_node_id is not None,
            },
            correlation_id=correlation_id,
        )
        if self._case_repo is not None:
            self._case_repo.save_fields(case_id, fields, fields.extraction_method)
        return fields

    def recompute(self, case_id: str) -> OrchestrationResult:
        """Recompute recommendation for an existing non-terminal case."""
        if self._case_repo is None:
            raise ServiceUnavailableError(
                "Case repository is required to recompute an existing case"
            )
        existing = self._case_repo.get(case_id)
        if existing is None:
            raise NotFoundError(f"Case '{case_id}' not found")
        if existing.status not in _RECOMPUTABLE_STATUSES:
            raise ConflictError(
                f"Case '{case_id}' is {existing.status.value}; only processing or "
                "pending_review cases can be recomputed"
            )

        correlation_id = str(uuid4())
        events: list[AuditEvent] = []
        flags: list[str] = []
        active_text = (
            existing.transcript_edited or existing.transcript or existing.raw_text
        )

        if (
            existing.patient_fields is not None
            and existing.patient_fields.extraction_method is ExtractionMethod.OPERATOR
        ):
            fields = _apply_location_aliases(
                existing.patient_fields, self._location_aliases
            )
            if fields != existing.patient_fields:
                self._case_repo.save_fields(case_id, fields, ExtractionMethod.OPERATOR)
        else:
            fields = self._extract_and_persist_fields(
                case_id=case_id,
                text=active_text,
                flags=flags,
                events=events,
                correlation_id=correlation_id,
            )

        return self._run_downstream(
            case_id=case_id,
            fields=fields,
            snippet_text=active_text,
            flags=flags,
            events=events,
            transition_to_pending=(existing.status is CaseStatus.PROCESSING),
            correlation_id=correlation_id,
        )


__all__ = [
    "TriageOrchestrator",
    "compose_template_summary",
    "derive_required_facilities",
]
