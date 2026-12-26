"""Allowlisted tool protocol, typed wrappers, and bounded ToolRegistry.

Follows ``docs/13_AI_AGENT_DESIGN.md`` sections 3.1, 3.2, and 6:
- Only tools listed in ``ToolName`` can be registered or invoked.
- Arguments are validated with Pydantic (``extra="forbid"``) before execution.
- Outputs are validated against ``output_model`` after execution.
- Exceptions and timeouts are captured into typed ``ToolResult`` failures rather
  than propagating uncaught into composition or causing accidental approval.
- Audit payloads record safe redacted metadata (tool name, arg keys, timing,
  error code) and never prompts, secrets, raw audio, or stack traces.
"""

from __future__ import annotations

import concurrent.futures
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, Protocol, TypeVar

from pydantic import BaseModel
from pydantic import ValidationError as PydanticValidationError

from triage.agent.schemas import (
    AmbulanceServiceProtocol,
    ASRAdapterProtocol,
    AuditStoreProtocol,
    ComparisonRouteArgs,
    ComparisonRouteOutput,
    ExtractFieldsArgs,
    ExtractorProtocol,
    FindAmbulancesArgs,
    HospitalServiceProtocol,
    RecommendHospitalsArgs,
    RecordAuditArgs,
    RecordAuditOutput,
    RetrieveProtocolsArgs,
    RetrieveProtocolsOutput,
    RouteComparatorProtocol,
    SafetyValidatorProtocol,
    ToolName,
    ToolResult,
    TranscribeAudioArgs,
    ValidateSafetyArgs,
)
from triage.core.exceptions import (
    ServiceUnavailableError,
    TriageError,
    TriageValidationError,
)
from triage.core.models import (
    AmbulanceRecommendation,
    AuditEvent,
    HospitalRecommendation,
    PatientFields,
    SafetyResult,
    TranscriptResult,
)
from triage.rag.retriever import Retriever
from triage.safety.review import GuardedAuditRepository, redact_audit_payload
from triage.safety.rules import DeterministicSafetyValidator, SafetyContext

TIn = TypeVar("TIn", bound=BaseModel)
TOut = TypeVar("TOut", bound=BaseModel)

ALLOWED_TOOL_NAMES: frozenset[str] = frozenset(member.value for member in ToolName)


class Tool(Protocol):
    """Typed tool interface enforced by ``ToolRegistry``."""

    @property
    def name(self) -> ToolName: ...

    @property
    def input_model(self) -> type[BaseModel]: ...

    @property
    def output_model(self) -> type[BaseModel]: ...

    def run(self, args: BaseModel) -> BaseModel: ...


class FunctionTool(Generic[TIn, TOut]):
    """Concrete wrapper binding a callable to a strict input/output schema pair."""

    def __init__(
        self,
        *,
        name: ToolName,
        input_model: type[TIn],
        output_model: type[TOut],
        handler: Callable[[TIn], TOut],
    ) -> None:
        self._name = name
        self._input_model = input_model
        self._output_model = output_model
        self._handler = handler

    @property
    def name(self) -> ToolName:
        return self._name

    @property
    def input_model(self) -> type[BaseModel]:
        return self._input_model

    @property
    def output_model(self) -> type[BaseModel]:
        return self._output_model

    def run(self, args: BaseModel) -> BaseModel:
        if not isinstance(args, self._input_model):
            raise TriageValidationError(
                f"Tool '{self._name.value}' expected {self._input_model.__name__}"
            )
        return self._handler(args)


@dataclass(frozen=True)
class ToolExecutionRecord:
    """Safe audit/telemetry record for one tool invocation attempt."""

    tool_name: str
    ok: bool
    error_code: str | None
    runtime_ms: float
    arg_keys: tuple[str, ...]


def _dump_model_for_revalidation(instance: BaseModel) -> dict[str, Any]:
    """Dump a Pydantic model including any unvalidated extra attributes."""
    dumped: dict[str, Any] = instance.model_dump(mode="python", warnings=False)
    extra_attrs: dict[str, Any] = {
        key: val
        for key, val in vars(instance).items()
        if not key.startswith("_") and key not in type(instance).model_fields
    }
    if instance.__pydantic_extra__:
        extra_attrs.update(instance.__pydantic_extra__)
    dumped.update(extra_attrs)
    return dumped


class ToolRegistry:
    """Allowlisted registry executing validated tools with error/timeout capture."""

    def __init__(
        self,
        *,
        audit_repo: AuditStoreProtocol | None = None,
        default_timeout_sec: float | None = None,
    ) -> None:
        if default_timeout_sec is not None and default_timeout_sec <= 0.0:
            raise TriageValidationError("default_timeout_sec must be > 0")
        self._tools: dict[str, Tool] = {}
        self._audit_repo: AuditStoreProtocol | None = (
            audit_repo
            if audit_repo is None or isinstance(audit_repo, GuardedAuditRepository)
            else GuardedAuditRepository(audit_repo)
        )
        self._default_timeout_sec = default_timeout_sec
        self._history: list[ToolExecutionRecord] = []

    @property
    def registered_names(self) -> tuple[str, ...]:
        """Return registered allowlisted tool names in sorted order."""
        return tuple(sorted(self._tools.keys()))

    @property
    def history(self) -> tuple[ToolExecutionRecord, ...]:
        """Return immutable execution history for offline telemetry and testing."""
        return tuple(self._history)

    def register(self, tool: Tool) -> None:
        """Register one allowlisted tool; rejects unknown or duplicate names."""
        name_value = (
            tool.name.value if isinstance(tool.name, ToolName) else str(tool.name)
        )
        if name_value not in ALLOWED_TOOL_NAMES:
            raise TriageValidationError(f"Tool '{name_value}' is not allowlisted")
        if name_value in self._tools:
            raise TriageValidationError(f"Tool '{name_value}' is already registered")
        self._tools[name_value] = tool

    def has_tool(self, name: str | ToolName) -> bool:
        key = name.value if isinstance(name, ToolName) else str(name)
        return key in self._tools

    def _record_audit_error(
        self,
        *,
        tool_name: str,
        error_code: str,
        arg_keys: tuple[str, ...],
        arg_type: str,
        case_id: str | None,
        correlation_id: str | None,
    ) -> None:
        if self._audit_repo is None:
            return
        try:
            self._audit_repo.append(
                AuditEvent(
                    case_id=case_id,
                    event_type="error",
                    actor="agent",
                    payload=redact_audit_payload(
                        {
                            "stage": "tool_registry",
                            "tool_name": tool_name,
                            "error_code": error_code,
                            "arg_keys": list(arg_keys),
                            "arg_type": arg_type,
                        }
                    ),
                    correlation_id=correlation_id,
                )
            )
        except TriageError:
            raise
        except Exception as exc:
            raise ServiceUnavailableError(
                "Audit log write failed during tool error handling; failing closed."
            ) from exc

    def _execute_with_optional_timeout(
        self,
        tool: Tool,
        validated_args: BaseModel,
        timeout_sec: float | None,
    ) -> BaseModel:
        if timeout_sec is None:
            return tool.run(validated_args)
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        future = executor.submit(tool.run, validated_args)
        try:
            return future.result(timeout=timeout_sec)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)

    def run(
        self,
        name: str | ToolName,
        raw_args: Any,
        *,
        case_id: str | None = None,
        correlation_id: str | None = None,
        timeout_sec: float | None = None,
    ) -> ToolResult:
        """Validate args, run an allowlisted tool, validate output, capture errors."""
        tool_name = name.value if isinstance(name, ToolName) else str(name).strip()
        arg_type = type(raw_args).__name__
        if isinstance(raw_args, dict):
            arg_keys = tuple(sorted(str(k) for k in raw_args.keys()))
        elif isinstance(raw_args, BaseModel):
            extra_keys = {
                key
                for key in vars(raw_args)
                if not key.startswith("_") and key not in type(raw_args).model_fields
            }
            if raw_args.__pydantic_extra__:
                extra_keys.update(str(k) for k in raw_args.__pydantic_extra__)
            arg_keys = tuple(
                sorted(
                    {str(k) for k in type(raw_args).model_fields.keys()} | extra_keys
                )
            )
        else:
            arg_keys = ()
        started = time.perf_counter()

        def _fail(code: str, message: str) -> ToolResult:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            self._history.append(
                ToolExecutionRecord(
                    tool_name=tool_name or "<empty>",
                    ok=False,
                    error_code=code,
                    runtime_ms=elapsed_ms,
                    arg_keys=arg_keys,
                )
            )
            self._record_audit_error(
                tool_name=tool_name or "<empty>",
                error_code=code,
                arg_keys=arg_keys,
                arg_type=arg_type,
                case_id=case_id,
                correlation_id=correlation_id,
            )
            return ToolResult(
                tool_name=tool_name or "unknown_tool",
                ok=False,
                output=None,
                error_code=code,
                error_message=message,
                runtime_ms=elapsed_ms,
            )

        if tool_name not in ALLOWED_TOOL_NAMES:
            return _fail(
                "invalid_tool_call",
                f"Tool '{tool_name}' is not in the allowlist.",
            )
        tool = self._tools.get(tool_name)
        if tool is None:
            return _fail(
                "tool_not_configured",
                f"Allowlisted tool '{tool_name}' is not registered.",
            )

        # Validate arguments strictly against input_model (always re-validating
        # existing BaseModel instances so model_construct cannot bypass checks).
        try:
            if isinstance(raw_args, tool.input_model):
                validated_args: BaseModel = tool.input_model.model_validate(
                    _dump_model_for_revalidation(raw_args)
                )
            elif isinstance(raw_args, dict):
                validated_args = tool.input_model.model_validate(raw_args)
            else:
                return _fail(
                    "invalid_tool_args",
                    f"Tool '{tool_name}' received unsupported argument payload.",
                )
        except (PydanticValidationError, TypeError, ValueError, AttributeError):
            return _fail(
                "invalid_tool_args",
                f"Arguments for tool '{tool_name}' failed schema validation.",
            )

        effective_timeout = (
            timeout_sec if timeout_sec is not None else self._default_timeout_sec
        )
        try:
            raw_output = self._execute_with_optional_timeout(
                tool, validated_args, effective_timeout
            )
        except concurrent.futures.TimeoutError:
            return _fail(
                "tool_timeout",
                f"Tool '{tool_name}' timed out.",
            )
        except TriageError as exc:
            return _fail(exc.code, exc.message)
        except Exception:
            return _fail(
                "tool_execution_error",
                f"Tool '{tool_name}' failed safely during execution.",
            )

        # Validate output strictly against output_model (including re-validation).
        try:
            if isinstance(raw_output, tool.output_model):
                validated_output: BaseModel = tool.output_model.model_validate(
                    _dump_model_for_revalidation(raw_output)
                )
            else:
                validated_output = tool.output_model.model_validate(raw_output)
        except (PydanticValidationError, TypeError, ValueError, AttributeError):
            return _fail(
                "invalid_tool_output",
                f"Tool '{tool_name}' returned an invalid output schema.",
            )

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        self._history.append(
            ToolExecutionRecord(
                tool_name=tool_name,
                ok=True,
                error_code=None,
                runtime_ms=elapsed_ms,
                arg_keys=arg_keys,
            )
        )
        return ToolResult(
            tool_name=tool_name,
            ok=True,
            output=validated_output,
            error_code=None,
            error_message=None,
            runtime_ms=elapsed_ms,
        )


def make_transcribe_audio_tool(
    asr: ASRAdapterProtocol,
) -> FunctionTool[TranscribeAudioArgs, TranscriptResult]:
    """Wrap an injected M2 ASR adapter as an allowlisted tool."""
    return FunctionTool(
        name=ToolName.TRANSCRIBE_AUDIO,
        input_model=TranscribeAudioArgs,
        output_model=TranscriptResult,
        handler=lambda args: asr.transcribe(args.audio_ref, language=args.language),
    )


def make_extract_fields_tool(
    extractor: ExtractorProtocol,
) -> FunctionTool[ExtractFieldsArgs, PatientFields]:
    """Wrap an injected M2 extractor as an allowlisted tool returning PatientFields."""

    def _run(args: ExtractFieldsArgs) -> PatientFields:
        result = extractor.extract(args.text)
        if isinstance(result, PatientFields):
            return result
        return result.fields

    return FunctionTool(
        name=ToolName.EXTRACT_FIELDS,
        input_model=ExtractFieldsArgs,
        output_model=PatientFields,
        handler=_run,
    )


def make_retrieve_protocols_tool(
    retriever: Retriever,
) -> FunctionTool[RetrieveProtocolsArgs, RetrieveProtocolsOutput]:
    """Wrap the real M3 Retriever as an allowlisted tool."""
    return FunctionTool(
        name=ToolName.RETRIEVE_PROTOCOLS,
        input_model=RetrieveProtocolsArgs,
        output_model=RetrieveProtocolsOutput,
        handler=lambda args: RetrieveProtocolsOutput(
            chunks=retriever.retrieve(args.query, top_k=args.top_k)
        ),
    )


def make_find_ambulances_tool(
    ambulance_service: AmbulanceServiceProtocol,
) -> FunctionTool[FindAmbulancesArgs, AmbulanceRecommendation]:
    """Wrap an injected M4 ambulance service as an allowlisted tool."""
    return FunctionTool(
        name=ToolName.FIND_AVAILABLE_AMBULANCES,
        input_model=FindAmbulancesArgs,
        output_model=AmbulanceRecommendation,
        handler=lambda args: ambulance_service.recommend(args.origin_node_id),
    )


def make_comparison_route_tool(
    route_comparator: RouteComparatorProtocol,
) -> FunctionTool[ComparisonRouteArgs, ComparisonRouteOutput]:
    """Wrap an injected M4 A*-vs-Dijkstra comparator as an allowlisted tool."""
    return FunctionTool(
        name=ToolName.COMPARISON_ROUTE,
        input_model=ComparisonRouteArgs,
        output_model=ComparisonRouteOutput,
        handler=lambda args: route_comparator.compare(
            args.origin_node_id, args.destination_node_id
        ),
    )


def make_recommend_hospitals_tool(
    hospital_service: HospitalServiceProtocol,
) -> FunctionTool[RecommendHospitalsArgs, HospitalRecommendation]:
    """Wrap an injected M4 hospital service as an allowlisted tool."""
    return FunctionTool(
        name=ToolName.RECOMMEND_HOSPITALS,
        input_model=RecommendHospitalsArgs,
        output_model=HospitalRecommendation,
        handler=lambda args: hospital_service.recommend(
            args.origin_node_id, frozenset(args.required_facilities)
        ),
    )


def make_validate_safety_tool(
    safety_validator: SafetyValidatorProtocol,
) -> FunctionTool[ValidateSafetyArgs, SafetyResult]:
    """Wrap an injected M3 safety validator as an allowlisted tool."""

    def _run(args: ValidateSafetyArgs) -> SafetyResult:
        has_context = any(
            item is not None
            for item in (
                args.source_text,
                args.asr_status,
                args.asr_duration_sec,
                args.asr_confidence,
                args.tool_ambulance,
                args.tool_hospitals,
                args.retrieved_chunks,
                args.secondary_fields,
                args.valid_graph_node_ids,
            )
        )
        if has_context and isinstance(safety_validator, DeterministicSafetyValidator):
            ctx = SafetyContext(
                source_text=args.source_text,
                asr_status=args.asr_status,
                asr_duration_sec=args.asr_duration_sec,
                asr_confidence=args.asr_confidence,
                tool_ambulance=args.tool_ambulance,
                tool_hospitals=args.tool_hospitals,
                retrieved_chunks=args.retrieved_chunks,
                secondary_fields=args.secondary_fields,
                valid_graph_node_ids=args.valid_graph_node_ids,
            )
            return safety_validator.validate_with_context(
                args.draft,
                set(args.retrieved_ids),
                set(args.tool_resource_ids),
                context=ctx,
            )
        return safety_validator.validate(
            args.draft, set(args.retrieved_ids), set(args.tool_resource_ids)
        )

    return FunctionTool(
        name=ToolName.VALIDATE_SAFETY,
        input_model=ValidateSafetyArgs,
        output_model=SafetyResult,
        handler=_run,
    )


def make_record_audit_tool(
    audit_repo: AuditStoreProtocol,
) -> FunctionTool[RecordAuditArgs, RecordAuditOutput]:
    """Wrap an injected M1 audit repository as an allowlisted redacted tool."""
    guarded: AuditStoreProtocol = (
        audit_repo
        if isinstance(audit_repo, GuardedAuditRepository)
        else GuardedAuditRepository(audit_repo)
    )

    def _run(args: RecordAuditArgs) -> RecordAuditOutput:
        sanitized = args.event.model_copy(
            update={"payload": redact_audit_payload(args.event.payload)}
        )
        return RecordAuditOutput(audit_id=guarded.append(sanitized))

    return FunctionTool(
        name=ToolName.RECORD_AUDIT,
        input_model=RecordAuditArgs,
        output_model=RecordAuditOutput,
        handler=_run,
    )


__all__ = [
    "ALLOWED_TOOL_NAMES",
    "FunctionTool",
    "Tool",
    "ToolExecutionRecord",
    "ToolRegistry",
    "make_comparison_route_tool",
    "make_extract_fields_tool",
    "make_find_ambulances_tool",
    "make_recommend_hospitals_tool",
    "make_record_audit_tool",
    "make_retrieve_protocols_tool",
    "make_transcribe_audio_tool",
    "make_validate_safety_tool",
]
