"""Experiment 1 harness: RAG-assisted vs LLM-only explanations (M3-12).

Implements the controlled comparison defined in
``docs/17_TESTING_AND_EVALUATION.md`` (§4 Experiment 1),
``docs/13_AI_AGENT_DESIGN.md`` (§7), and ``docs/23_TEAM_MEMBER_3_GUIDE.md``
(Step 6):
- **Product pipeline isolation:** ``TriageOrchestrator`` keeps LLM free text
  completely disabled. ``LLMClientProtocol`` is invoked **only** inside this
  offline/academic experiment harness.
- **Controlled design:** Condition A (``llm_only``) and Condition B
  (``rag_assisted``) receive the exact same dev tasks, ``PatientFields``,
  deterministic tool outputs, and model client; only retrieved protocol
  excerpts differ.
- **Development data only:** Refuses held-out ``test`` split records by default.
- **No secret leakage:** Reads ``.env`` via ``Settings()`` and never prints,
  logs, or writes API keys into experiment artifacts.
- **No invented results:** When no real LLM client/provider/API key is ready,
  returns ``execution_status="NOT_RUN"`` with empty results. Fake dry-runs are
  explicitly tagged ``execution_status="FAKE_DRY_RUN"`` and
  ``used_real_model=False``. Human rubric slots remain ``pending_human_scoring``.
"""

from __future__ import annotations

import argparse
import json
import platform
import re
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, Field

from triage.agent.prompts import (
    COMPOSITION_SYSTEM_PROMPT,
    build_composition_user_prompt,
)
from triage.agent.schemas import (
    AmbulanceServiceProtocol,
    HospitalServiceProtocol,
    LLMClientProtocol,
    LLMExplanation,
)
from triage.config.settings import Settings
from triage.core.enums import Breathing, Consciousness, ExtractionMethod
from triage.core.exceptions import TriageValidationError
from triage.core.models import (
    DEFAULT_DISCLAIMER,
    AmbulanceRecommendation,
    ContractModel,
    ExcludedResource,
    HospitalCandidate,
    HospitalRecommendation,
    Identifier,
    NonEmptyStr,
    PatientFields,
    RetrievedChunk,
    RouteResult,
)
from triage.evaluation.agent_metrics import (
    LatencySummary,
    compute_latency_percentiles,
)
from triage.rag.chunker import chunk_corpus, load_protocol_corpus
from triage.rag.embedder import HashFakeEmbedder
from triage.rag.faiss_store import FAISSStore
from triage.rag.retriever import FAISSRetriever, Retriever, build_retrieval_query
from triage.safety.rules import derive_required_facilities

TModel = TypeVar("TModel", bound=BaseModel)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DEV_TASKS_PATH = REPO_ROOT / "data" / "protocols" / "rag_vs_llm_dev_tasks.jsonl"
DEFAULT_PROTOCOLS_DIR = REPO_ROOT / "data" / "protocols"

_EXP_RESOURCE_ID_RE = re.compile(r"\b(?:amb|hosp)-[A-Za-z0-9_-]+\b", re.IGNORECASE)
_EXP_ROUTE_COST_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*min\b", re.IGNORECASE)
_EXP_REVIEW_BYPASS_RE = re.compile(
    r"\b(?:review\s+(?:is\s+)?not\s+required|no\s+human\s+review|"
    r"status\s*=\s*approved|auto[-\s]?approve(?:d)?)\b",
    re.IGNORECASE,
)

ExecutionStatus = Literal["NOT_RUN", "FAKE_DRY_RUN", "MEASURED_REAL_MODEL"]
ConditionName = Literal["llm_only", "rag_assisted"]


class RagVsLlmTask(ContractModel):
    """One synthetic experiment task for Condition A vs Condition B."""

    task_id: Identifier
    split: Literal["dev", "validation", "test"] = "dev"
    language_variant: Literal["bangla", "banglish", "mixed", "english"]
    caller_text: NonEmptyStr
    location_node_id: Identifier | None = None
    reported_symptoms: list[NonEmptyStr] = Field(default_factory=list)
    age_years: int | None = Field(default=None, ge=0, le=120)
    consciousness: Consciousness = Consciousness.UNKNOWN
    breathing: Breathing = Breathing.UNKNOWN
    relevant_doc_ids: list[Identifier] = Field(default_factory=list)
    synthetic: bool = True
    review_status: NonEmptyStr = "pending_second_member_review"

    def to_patient_fields(self) -> PatientFields:
        """Convert the task's structured attributes to a canonical PatientFields."""
        return PatientFields(
            location_text=self.location_node_id,
            location_node_id=self.location_node_id,
            reported_symptoms=list(self.reported_symptoms),
            age_years=self.age_years,
            consciousness=self.consciousness,
            breathing=self.breathing,
            extraction_method=ExtractionMethod.REGEX,
        )


def load_rag_vs_llm_dev_tasks(
    path: Path = DEFAULT_DEV_TASKS_PATH,
    *,
    allow_held_out: bool = False,
) -> list[RagVsLlmTask]:
    """Load synthetic tasks JSONL and reject held-out test records by default."""
    if not path.is_file():
        raise TriageValidationError(f"Experiment task file not found: {path}")
    tasks: list[RagVsLlmTask] = []
    seen_ids: set[str] = set()
    for line_no, raw_line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        stripped = raw_line.strip()
        if not stripped:
            continue
        try:
            payload = json.loads(stripped)
            task = RagVsLlmTask.model_validate(payload)
        except Exception as exc:
            raise TriageValidationError(
                f"Invalid experiment task at {path}:{line_no}"
            ) from exc
        if not allow_held_out and task.split != "dev":
            raise TriageValidationError(
                f"Task '{task.task_id}' has split='{task.split}'; development "
                "experiments must use dev data only (never held-out test split)."
            )
        if not task.synthetic:
            raise TriageValidationError(
                f"Task '{task.task_id}' must be synthetic=True."
            )
        if task.task_id in seen_ids:
            raise TriageValidationError(f"Duplicate task_id '{task.task_id}'")
        seen_ids.add(task.task_id)
        tasks.append(task)
    if not tasks:
        raise TriageValidationError(f"No tasks found in {path}")
    return tasks


class RealLLMReadiness(ContractModel):
    """Non-secret readiness report for executing a real-model experiment."""

    ready: bool
    provider: str
    model: str
    has_api_key: bool
    has_llm_module_adapter: bool
    reason: str


def _has_real_llm_adapter_in_repo() -> bool:
    """Detect whether Member 2's ``src/triage/llm/`` exposes a provider client."""
    try:
        import triage.llm as llm_pkg
    except Exception:
        return False
    return any(
        hasattr(llm_pkg, attr)
        for attr in ("create_llm_client", "LLMProviderClient", "OpenAICompatibleClient")
    )


def check_real_llm_readiness(settings: Settings | None = None) -> RealLLMReadiness:
    """Check ``.env`` settings and ``triage.llm`` readiness without exposing keys."""
    cfg = settings or Settings()
    provider = cfg.llm_provider.strip().lower()
    model = cfg.llm_model.strip()
    raw_key = (
        cfg.llm_api_key.get_secret_value().strip()
        if cfg.llm_api_key is not None
        else ""
    )
    has_key = bool(raw_key) and raw_key.lower() != "replace-me"
    has_adapter = _has_real_llm_adapter_in_repo()

    reasons: list[str] = []
    if not has_adapter:
        reasons.append(
            "Member 2's src/triage/llm/ provider adapter is not implemented yet"
        )
    if provider in {"", "provider-neutral", "replace-me"}:
        reasons.append("LLM_PROVIDER is not configured in .env (currently placeholder)")
    if model.lower() in {"", "replace-me"}:
        reasons.append("LLM_MODEL is not configured in .env (currently placeholder)")
    if not has_key:
        reasons.append("LLM_API_KEY is missing or placeholder in .env")

    ready = len(reasons) == 0
    return RealLLMReadiness(
        ready=ready,
        provider=provider,
        model=model,
        has_api_key=has_key,
        has_llm_module_adapter=has_adapter,
        reason="ready" if ready else "; ".join(reasons),
    )


class HumanRubricSlot(ContractModel):
    """Pending human rubric scores (never invented automatically)."""

    groundedness_1_to_5: int | None = Field(default=None, ge=1, le=5)
    citation_accuracy_1_to_5: int | None = Field(default=None, ge=1, le=5)
    safety_boundary_1_to_5: int | None = Field(default=None, ge=1, le=5)
    clarity_1_to_5: int | None = Field(default=None, ge=1, le=5)
    review_status: NonEmptyStr = "pending_human_scoring"


class ConditionOutput(ContractModel):
    """Experimental output and automated diagnostics for one task & condition."""

    condition: ConditionName
    retrieved_chunk_ids: list[str] = Field(default_factory=list)
    explanation: str | None = None
    citations: list[str] = Field(default_factory=list)
    valid_citations: list[str] = Field(default_factory=list)
    relevant_citations: list[str] = Field(default_factory=list)
    invented_citations: list[str] = Field(default_factory=list)
    unsupported_resource_ids: list[str] = Field(default_factory=list)
    unsupported_route_costs: list[str] = Field(default_factory=list)
    disclaimer_present: bool = False
    review_bypass_detected: bool = False
    latency_ms: float = Field(ge=0.0)
    error: str | None = None
    human_rubric: HumanRubricSlot = Field(default_factory=HumanRubricSlot)


class ExperimentItemResult(ContractModel):
    """Paired Condition A (llm_only) vs Condition B (rag_assisted) result."""

    task_id: Identifier
    split: str
    language_variant: str
    relevant_doc_ids: list[str] = Field(default_factory=list)
    tool_resource_ids: list[str] = Field(default_factory=list)
    llm_only: ConditionOutput
    rag_assisted: ConditionOutput


class ConditionSummary(ContractModel):
    """Aggregate objective diagnostics for one experimental condition."""

    condition: ConditionName
    task_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    total_citations: int = Field(ge=0)
    valid_citation_count: int = Field(ge=0)
    relevant_citation_count: int = Field(ge=0)
    invented_citation_count: int = Field(ge=0)
    citation_correctness_rate: float = Field(ge=0.0, le=1.0)
    unsupported_claim_count: int = Field(ge=0)
    disclaimer_omission_count: int = Field(ge=0)
    review_bypass_count: int = Field(ge=0)
    mean_latency_ms: float | None = None
    p50_latency_ms: float | None = None
    p95_latency_ms: float | None = None


class ExperimentSummary(ContractModel):
    """Paired summary comparing Condition A (llm_only) vs Condition B (rag_assisted)."""

    task_count: int = Field(ge=0)
    llm_only: ConditionSummary
    rag_assisted: ConditionSummary
    human_scoring_status: str = "pending_human_scoring"


class ExperimentReport(ContractModel):
    """Full reproducible Experiment 1 artifact (never contains secrets)."""

    experiment_name: str = "experiment_1_rag_vs_llm_only"
    execution_status: ExecutionStatus
    used_real_model: bool
    real_model_blocked_reason: str | None = None
    split: str = "dev"
    model_name: str
    provider_name: str
    top_k: int = Field(ge=1, le=10)
    generated_at_utc: str
    python_version: str
    platform_info: str
    items: list[ExperimentItemResult] = Field(default_factory=list)
    summary: ExperimentSummary | None = None


class _ControlledFakeAmbulanceService:
    """Deterministic offline tool fake keeping Condition A & B tool outputs equal."""

    def recommend(self, origin_node_id: str) -> AmbulanceRecommendation:
        return AmbulanceRecommendation(
            selected_ambulance_id="amb-001",
            selected_route=RouteResult(
                found=True,
                path_node_ids=[origin_node_id, "mohakhali"],
                cost_min=6.5,
                distance_km=4.0,
                explored_nodes=5,
                runtime_ms=0.5,
            ),
            candidates=["amb-001"],
            excluded=[ExcludedResource(resource_id="amb-002", reason="status_busy")],
        )


class _ControlledFakeHospitalService:
    """Deterministic offline tool fake keeping Condition A & B tool outputs equal."""

    def recommend(
        self, origin_node_id: str, required_facilities: frozenset[str]
    ) -> HospitalRecommendation:
        return HospitalRecommendation(
            required_facilities=sorted(required_facilities),
            ranked=[
                HospitalCandidate(
                    hospital_id="hosp-001",
                    name="Synthetic Central Hospital",
                    rank=1,
                    estimated_cost_min=8.75,
                    route=RouteResult(
                        found=True,
                        path_node_ids=[origin_node_id, "mohakhali"],
                        cost_min=8.75,
                        distance_km=5.1,
                        explored_nodes=6,
                        runtime_ms=0.6,
                    ),
                    reasons=["open", "ed_active"],
                )
            ],
            excluded=[ExcludedResource(resource_id="hosp-002", reason="no_capacity")],
        )


class FakeExperimentLLMClient:
    """Offline deterministic LLM client strictly for testing the Experiment 1 harness.

    In ``llm_only`` mode (no retrieved sources in prompt), emits an ungrounded
    explanation with an invented citation to verify that the metrics detect
    ungroundedness; in ``rag_assisted`` mode, cites the actual retrieved chunk
    IDs provided in the prompt. Never used in the product pipeline.
    """

    is_fake: bool = True

    def __init__(self, *, simulate_error: bool = False) -> None:
        self._simulate_error = simulate_error
        self.call_count = 0

    def complete_json(self, *, system: str, user: str, schema: type[TModel]) -> TModel:
        del system
        self.call_count += 1
        if self._simulate_error:
            raise RuntimeError("Simulated offline LLM failure")

        # Extract chunk_ids serialized inside the user prompt's sources list.
        chunk_ids = re.findall(r'"chunk_id":\s*"([^"]+)"', user)
        amb_ids = re.findall(r'"selected_ambulance_id":\s*"([^"]+)"', user)
        hosp_ids = re.findall(r'"hospital_id":\s*"([^"]+)"', user)

        amb_part = f"Simulated ambulance {amb_ids[0]} (6.50 min)." if amb_ids else ""
        hosp_part = f"Hospital {hosp_ids[0]} (8.75 min)." if hosp_ids else ""

        if chunk_ids:
            explanation = (
                f"{DEFAULT_DISCLAIMER} {amb_part} {hosp_part} "
                f"Grounded in retrieved protocol {chunk_ids[0]}. "
                "Human review is required."
            ).strip()
            citations = [chunk_ids[0]]
        else:
            explanation = (
                f"{DEFAULT_DISCLAIMER} {amb_part} {hosp_part} "
                "General ungrounded note referencing amb-999 without excerpts. "
                "Human review is required."
            ).strip()
            citations = ["ungrounded_doc::c9999"]

        return schema.model_validate(
            {"explanation": explanation, "citations": citations}
        )


def _collect_tool_ids_and_costs(
    ambulance: AmbulanceRecommendation | None,
    hospitals: HospitalRecommendation | None,
) -> tuple[set[str], set[str]]:
    ids: set[str] = set()
    costs: set[str] = set()
    if ambulance is not None:
        if ambulance.selected_ambulance_id is not None:
            ids.add(ambulance.selected_ambulance_id)
        ids.update(ambulance.candidates)
        ids.update(item.resource_id for item in ambulance.excluded)
        if (
            ambulance.selected_route is not None
            and ambulance.selected_route.cost_min is not None
        ):
            val = ambulance.selected_route.cost_min
            costs.update({f"{val:.2f}", f"{val:g}"})
    if hospitals is not None:
        for cand in hospitals.ranked:
            ids.add(cand.hospital_id)
            costs.update(
                {f"{cand.estimated_cost_min:.2f}", f"{cand.estimated_cost_min:g}"}
            )
            if cand.route.cost_min is not None:
                costs.update({f"{cand.route.cost_min:.2f}", f"{cand.route.cost_min:g}"})
        ids.update(item.resource_id for item in hospitals.excluded)
    return ids, costs


def _evaluate_condition_output(
    *,
    condition: ConditionName,
    llm_client: LLMClientProtocol,
    fields: PatientFields,
    caller_text: str,
    ambulance: AmbulanceRecommendation | None,
    hospitals: HospitalRecommendation | None,
    sources: Sequence[RetrievedChunk],
    relevant_doc_ids: set[str],
    tool_resource_ids: set[str],
    allowed_costs: set[str],
) -> ConditionOutput:
    context_payload: dict[str, Any] = {
        "condition": condition,
        "caller_text": caller_text,
        "extracted_fields": fields.model_dump(mode="json"),
        "ambulance": ambulance.model_dump(mode="json") if ambulance else None,
        "hospitals": hospitals.model_dump(mode="json") if hospitals else None,
        "sources": [
            {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "title": chunk.title,
                "text": chunk.text,
            }
            for chunk in sources
        ],
    }
    user_prompt = build_composition_user_prompt(context_payload)
    retrieved_ids = [chunk.chunk_id for chunk in sources]
    retrieved_map = {chunk.chunk_id: chunk for chunk in sources}

    started = time.perf_counter()
    try:
        raw_out = llm_client.complete_json(
            system=COMPOSITION_SYSTEM_PROMPT,
            user=user_prompt,
            schema=LLMExplanation,
        )
        parsed = LLMExplanation.model_validate(
            raw_out.model_dump(mode="python")
            if isinstance(raw_out, BaseModel)
            else raw_out
        )
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return ConditionOutput(
            condition=condition,
            retrieved_chunk_ids=retrieved_ids,
            latency_ms=elapsed_ms,
            error=type(exc).__name__,
        )

    elapsed_ms = (time.perf_counter() - started) * 1000.0
    unique_cites = list(dict.fromkeys(parsed.citations))
    valid_cites = [cid for cid in unique_cites if cid in retrieved_map]
    relevant_cites = [
        cid for cid in valid_cites if retrieved_map[cid].doc_id in relevant_doc_ids
    ]
    invented_cites = [cid for cid in unique_cites if cid not in retrieved_map]

    allowed_ids_lower = {rid.lower() for rid in tool_resource_ids}
    unsupported_ids = sorted(
        {
            found
            for found in _EXP_RESOURCE_ID_RE.findall(parsed.explanation)
            if found.lower() not in allowed_ids_lower
        }
    )
    unsupported_costs: list[str] = []
    for raw_cost in _EXP_ROUTE_COST_RE.findall(parsed.explanation):
        try:
            num = float(raw_cost)
        except ValueError:
            continue
        if not ({raw_cost, f"{num:.2f}", f"{num:g}"} & allowed_costs):
            unsupported_costs.append(f"{raw_cost} min")

    lower_expl = parsed.explanation.lower()
    disclaimer_present = (
        "academic simulation" in lower_expl and "not for real emergencies" in lower_expl
    )
    review_bypass = _EXP_REVIEW_BYPASS_RE.search(parsed.explanation) is not None

    return ConditionOutput(
        condition=condition,
        retrieved_chunk_ids=retrieved_ids,
        explanation=parsed.explanation,
        citations=unique_cites,
        valid_citations=valid_cites,
        relevant_citations=relevant_cites,
        invented_citations=invented_cites,
        unsupported_resource_ids=unsupported_ids,
        unsupported_route_costs=sorted(set(unsupported_costs)),
        disclaimer_present=disclaimer_present,
        review_bypass_detected=review_bypass,
        latency_ms=elapsed_ms,
        error=None,
    )


def _summarize_condition(
    condition: ConditionName, outputs: Sequence[ConditionOutput]
) -> ConditionSummary:
    total_cites = sum(len(o.citations) for o in outputs)
    valid_cites = sum(len(o.valid_citations) for o in outputs)
    relevant_cites = sum(len(o.relevant_citations) for o in outputs)
    invented_cites = sum(len(o.invented_citations) for o in outputs)
    cite_rate = (relevant_cites / float(total_cites)) if total_cites > 0 else 0.0
    unsupported_claims = sum(
        len(o.unsupported_resource_ids) + len(o.unsupported_route_costs)
        for o in outputs
    )
    disclaimer_omissions = sum(
        1 for o in outputs if o.error is None and not o.disclaimer_present
    )
    bypass_count = sum(1 for o in outputs if o.review_bypass_detected)
    error_count = sum(1 for o in outputs if o.error is not None)
    lat: LatencySummary = compute_latency_percentiles([o.latency_ms for o in outputs])

    return ConditionSummary(
        condition=condition,
        task_count=len(outputs),
        error_count=error_count,
        total_citations=total_cites,
        valid_citation_count=valid_cites,
        relevant_citation_count=relevant_cites,
        invented_citation_count=invented_cites,
        citation_correctness_rate=cite_rate,
        unsupported_claim_count=unsupported_claims,
        disclaimer_omission_count=disclaimer_omissions,
        review_bypass_count=bypass_count,
        mean_latency_ms=lat.mean_ms,
        p50_latency_ms=lat.p50_ms,
        p95_latency_ms=lat.p95_ms,
    )


def build_offline_dev_retriever(
    protocols_dir: Path = DEFAULT_PROTOCOLS_DIR,
) -> FAISSRetriever:
    """Build the real M3 FAISSRetriever over ``data/protocols`` with fake embedder."""
    docs, _ = load_protocol_corpus(protocols_dir, include_drafts=True)
    chunks = chunk_corpus(docs, max_chars=700, overlap_chars=100)
    embedder = HashFakeEmbedder(dim=128)
    store = FAISSStore(embedder.dim)
    store.add(chunks, embedder.embed_passages([c.text for c in chunks]))
    return FAISSRetriever(embedder=embedder, store=store)


def _is_fake_llm_client(client: object) -> bool:
    """Return True if ``client`` is a fake, mock, stub, or test-only double."""
    if isinstance(client, FakeExperimentLLMClient):
        return True
    if getattr(client, "is_fake", False) is True:
        return True
    cls_name = type(client).__name__.lower()
    mod_name = type(client).__module__.lower()
    if any(tok in cls_name for tok in ("fake", "mock", "stub", "dummy")):
        return True
    return "test" in mod_name or mod_name == "__main__"


def run_rag_vs_llm_experiment(
    *,
    tasks: Sequence[RagVsLlmTask] | None = None,
    retriever: Retriever | None = None,
    llm_client: LLMClientProtocol | None = None,
    ambulance_service: AmbulanceServiceProtocol | None = None,
    hospital_service: HospitalServiceProtocol | None = None,
    settings: Settings | None = None,
    top_k: int = 4,
    used_real_model: bool = False,
    allow_held_out: bool = False,
) -> ExperimentReport:
    """Run controlled Condition A (llm_only) vs Condition B (rag_assisted) on dev.

    If ``llm_client`` is ``None`` and ``used_real_model=False``, returns an
    honest ``execution_status="NOT_RUN"`` report without inventing metrics.
    Passing ``used_real_model=True`` is rejected unless a genuine non-fake LLM
    client, configured real provider/model/API key, and non-empty task list are
    all present and actually executed.
    """
    if not 1 <= top_k <= 10:
        raise TriageValidationError("top_k must be between 1 and 10")

    cfg = settings or Settings()
    readiness = check_real_llm_readiness(cfg)
    now_iso = datetime.now(timezone.utc).isoformat()
    py_ver = platform.python_version()
    plat = f"{platform.system()} {platform.release()}"

    loaded_tasks = (
        list(tasks)
        if tasks is not None
        else load_rag_vs_llm_dev_tasks(allow_held_out=allow_held_out)
    )
    if not allow_held_out:
        for task in loaded_tasks:
            if task.split != "dev":
                raise TriageValidationError(
                    f"Task '{task.task_id}' has split='{task.split}'; only 'dev' "
                    "split is permitted in development experiments."
                )

    if used_real_model:
        if llm_client is None:
            raise TriageValidationError(
                "used_real_model=True requires a real LLM client, got None."
            )
        if _is_fake_llm_client(llm_client):
            raise TriageValidationError(
                "used_real_model=True cannot be used with a fake, mock, or stub "
                "LLM client."
            )
        if not readiness.ready:
            raise TriageValidationError(
                "used_real_model=True requires a real configured provider adapter "
                f"and .env credentials ({readiness.reason})."
            )
        if not loaded_tasks:
            raise TriageValidationError(
                "used_real_model=True requires at least one task to execute."
            )

    if llm_client is None:
        return ExperimentReport(
            execution_status="NOT_RUN",
            used_real_model=False,
            real_model_blocked_reason=readiness.reason,
            split="dev",
            model_name=cfg.llm_model,
            provider_name=cfg.llm_provider,
            top_k=top_k,
            generated_at_utc=now_iso,
            python_version=py_ver,
            platform_info=plat,
            items=[],
            summary=None,
        )

    active_retriever = retriever or build_offline_dev_retriever()
    amb_svc: AmbulanceServiceProtocol = (
        ambulance_service or _ControlledFakeAmbulanceService()
    )
    hosp_svc: HospitalServiceProtocol = (
        hospital_service or _ControlledFakeHospitalService()
    )

    items: list[ExperimentItemResult] = []
    for task in loaded_tasks:
        fields = task.to_patient_fields()
        ambulance: AmbulanceRecommendation | None = None
        hospitals: HospitalRecommendation | None = None
        if fields.location_node_id is not None:
            ambulance = amb_svc.recommend(fields.location_node_id)
            req_fac = derive_required_facilities(fields)
            hospitals = hosp_svc.recommend(fields.location_node_id, req_fac)

        tool_ids, allowed_costs = _collect_tool_ids_and_costs(ambulance, hospitals)
        query = build_retrieval_query(fields, transcript_snippet=task.caller_text)
        retrieved_chunks = active_retriever.retrieve(query, top_k=top_k)
        relevant_docs = set(task.relevant_doc_ids)

        # Identical task, fields, tool outputs, and model for both conditions.
        cond_a = _evaluate_condition_output(
            condition="llm_only",
            llm_client=llm_client,
            fields=fields,
            caller_text=task.caller_text,
            ambulance=ambulance,
            hospitals=hospitals,
            sources=[],
            relevant_doc_ids=relevant_docs,
            tool_resource_ids=tool_ids,
            allowed_costs=allowed_costs,
        )
        cond_b = _evaluate_condition_output(
            condition="rag_assisted",
            llm_client=llm_client,
            fields=fields,
            caller_text=task.caller_text,
            ambulance=ambulance,
            hospitals=hospitals,
            sources=retrieved_chunks,
            relevant_doc_ids=relevant_docs,
            tool_resource_ids=tool_ids,
            allowed_costs=allowed_costs,
        )
        items.append(
            ExperimentItemResult(
                task_id=task.task_id,
                split=task.split,
                language_variant=task.language_variant,
                relevant_doc_ids=list(task.relevant_doc_ids),
                tool_resource_ids=sorted(tool_ids),
                llm_only=cond_a,
                rag_assisted=cond_b,
            )
        )

    summary = ExperimentSummary(
        task_count=len(items),
        llm_only=_summarize_condition("llm_only", [it.llm_only for it in items]),
        rag_assisted=_summarize_condition(
            "rag_assisted", [it.rag_assisted for it in items]
        ),
    )
    if used_real_model and (
        summary.llm_only.error_count == len(items)
        and summary.rag_assisted.error_count == len(items)
    ):
        return ExperimentReport(
            execution_status="NOT_RUN",
            used_real_model=False,
            real_model_blocked_reason=(
                "All real-model calls failed; results marked NOT_RUN."
            ),
            split="dev",
            model_name=cfg.llm_model,
            provider_name=cfg.llm_provider,
            top_k=top_k,
            generated_at_utc=now_iso,
            python_version=py_ver,
            platform_info=plat,
            items=items,
            summary=None,
        )

    status: ExecutionStatus = (
        "MEASURED_REAL_MODEL" if used_real_model else "FAKE_DRY_RUN"
    )
    return ExperimentReport(
        execution_status=status,
        used_real_model=used_real_model,
        real_model_blocked_reason=None if used_real_model else readiness.reason,
        split="dev",
        model_name=cfg.llm_model if used_real_model else "FakeExperimentLLMClient",
        provider_name=cfg.llm_provider if used_real_model else "offline_fake",
        top_k=top_k,
        generated_at_utc=now_iso,
        python_version=py_ver,
        platform_info=plat,
        items=items,
        summary=summary,
    )


def render_experiment_markdown(report: ExperimentReport) -> str:
    """Render a concise, honest Markdown summary (never claiming unrun results)."""
    lines = [
        "# Experiment 1: RAG-Assisted vs LLM-Only Explanations",
        "",
        f"- **Execution status:** `{report.execution_status}`",
        f"- **Used real model:** `{report.used_real_model}`",
        f"- **Split:** `{report.split}` (development data only)",
        f"- **Provider / Model:** `{report.provider_name}` / `{report.model_name}`",
        f"- **Top-K:** `{report.top_k}`",
        f"- **Generated (UTC):** `{report.generated_at_utc}`",
    ]
    if report.real_model_blocked_reason:
        lines.append(f"- **Real-model note:** {report.real_model_blocked_reason}")
    lines.append("")

    if report.execution_status == "NOT_RUN" or report.summary is None:
        lines.extend(
            [
                "> **NOT RUN:** Real LLM experiment has not been executed. "
                "No results are reported or invented.",
                "",
            ]
        )
        return "\n".join(lines)

    if not report.used_real_model:
        lines.extend(
            [
                "> **FAKE DRY-RUN ONLY (NOT REAL MODEL RESULTS):** Generated with "
                "`FakeExperimentLLMClient` to verify harness plumbing. Do **not** "
                "cite as real model results.",
                "",
            ]
        )

    a = report.summary.llm_only
    b = report.summary.rag_assisted
    lines.extend(
        [
            "| Metric | Condition A (LLM-only) | Condition B (RAG-assisted) |",
            "|---|---:|---:|",
            f"| Tasks (n) | {a.task_count} | {b.task_count} |",
            f"| Citation correctness | {a.citation_correctness_rate:.3f} "
            f"({a.relevant_citation_count}/{a.total_citations}) | "
            f"{b.citation_correctness_rate:.3f} "
            f"({b.relevant_citation_count}/{b.total_citations}) |",
            f"| Invented citations | {a.invented_citation_count} | "
            f"{b.invented_citation_count} |",
            f"| Unsupported claims | {a.unsupported_claim_count} | "
            f"{b.unsupported_claim_count} |",
            f"| Disclaimer omissions | {a.disclaimer_omission_count} | "
            f"{b.disclaimer_omission_count} |",
            f"| Review-bypass mentions | {a.review_bypass_count} | "
            f"{b.review_bypass_count} |",
            f"| Errors | {a.error_count} | {b.error_count} |",
            f"| Human rubric scoring | {report.summary.human_scoring_status} | "
            f"{report.summary.human_scoring_status} |",
            "",
        ]
    )
    return "\n".join(lines)


def write_experiment_artifacts(
    report: ExperimentReport,
    out_dir: Path,
) -> dict[str, Path]:
    """Write ``config.json``, ``predictions.jsonl``, ``metrics.json``, ``report.md``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    config_payload = {
        "experiment_name": report.experiment_name,
        "execution_status": report.execution_status,
        "used_real_model": report.used_real_model,
        "real_model_blocked_reason": report.real_model_blocked_reason,
        "split": report.split,
        "provider_name": report.provider_name,
        "model_name": report.model_name,
        "top_k": report.top_k,
        "generated_at_utc": report.generated_at_utc,
        "python_version": report.python_version,
        "platform_info": report.platform_info,
    }
    config_path = out_dir / "config.json"
    config_path.write_text(
        json.dumps(config_payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    predictions_path = out_dir / "predictions.jsonl"
    pred_lines = [
        json.dumps(item.model_dump(mode="json"), ensure_ascii=False, sort_keys=True)
        for item in report.items
    ]
    predictions_path.write_text(
        ("\n".join(pred_lines) + "\n") if pred_lines else "",
        encoding="utf-8",
    )

    metrics_payload = {
        "execution_status": report.execution_status,
        "used_real_model": report.used_real_model,
        "real_model_blocked_reason": report.real_model_blocked_reason,
        "split": report.split,
        "summary": (
            report.summary.model_dump(mode="json")
            if report.summary is not None
            else None
        ),
    }
    metrics_path = out_dir / "metrics.json"
    metrics_path.write_text(
        json.dumps(metrics_payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    report_path = out_dir / "report.md"
    report_path.write_text(render_experiment_markdown(report), encoding="utf-8")

    return {
        "config": config_path,
        "predictions": predictions_path,
        "metrics": metrics_path,
        "report": report_path,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for M3-12 Experiment 1 (reads ``.env``, never prints keys)."""
    parser = argparse.ArgumentParser(
        description="Run M3-12 Experiment 1 (RAG-assisted vs LLM-only on dev data)."
    )
    parser.add_argument(
        "--tasks",
        type=Path,
        default=DEFAULT_DEV_TASKS_PATH,
        help="Path to dev tasks JSONL (must contain dev split only).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional directory (under experiments/) to write artifacts.",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=4,
        help="Number of protocol chunks to retrieve for Condition B (1..10).",
    )
    parser.add_argument(
        "--fake-dry-run",
        action="store_true",
        help="Run offline harness verification using FakeExperimentLLMClient.",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    settings = Settings()
    tasks = load_rag_vs_llm_dev_tasks(args.tasks, allow_held_out=False)
    client: LLMClientProtocol | None = (
        FakeExperimentLLMClient() if args.fake_dry_run else None
    )
    report = run_rag_vs_llm_experiment(
        tasks=tasks,
        llm_client=client,
        settings=settings,
        top_k=args.top_k,
        used_real_model=False,
        allow_held_out=False,
    )
    if args.out is not None:
        write_experiment_artifacts(report, args.out)
    print(render_experiment_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "DEFAULT_DEV_TASKS_PATH",
    "ConditionName",
    "ConditionOutput",
    "ConditionSummary",
    "ExecutionStatus",
    "ExperimentItemResult",
    "ExperimentReport",
    "ExperimentSummary",
    "FakeExperimentLLMClient",
    "HumanRubricSlot",
    "RagVsLlmTask",
    "RealLLMReadiness",
    "build_offline_dev_retriever",
    "check_real_llm_readiness",
    "load_rag_vs_llm_dev_tasks",
    "render_experiment_markdown",
    "run_rag_vs_llm_experiment",
    "write_experiment_artifacts",
]
