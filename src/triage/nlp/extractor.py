"""Structured LLM extraction and hybrid (regex + LLM) merging.

The extractor depends only on the provider-neutral ``LLMClient`` protocol. All
LLM-proposed values are post-validated against the source text and the
deterministic regex baseline before being accepted; unknown values remain unknown
and fabricated fields are rejected with explicit errors.
"""

from __future__ import annotations

from pathlib import Path

from triage.core.enums import Breathing, Consciousness, ExtractionMethod
from triage.core.exceptions import TriageError
from triage.core.models import ExtractionResult, PatientFields
from triage.llm.client import LLMClient
from triage.llm.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_user_prompt,
)
from triage.nlp.normalize import normalize_for_matching
from triage.nlp.regex_extractor import (
    DEFAULT_ALIASES_PATH,
    SYMPTOM_CODES,
    RegexExtractor,
    extract_fields as regex_extract_fields,
    load_location_aliases,
)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _ground_llm_fields(
    text: str,
    llm_fields: PatientFields,
    *,
    aliases_path: Path | None = None,
) -> tuple[PatientFields, list[str]]:
    """Accept only LLM values supported by the source text/regex baseline."""
    errors: list[str] = []
    normalized_source = normalize_for_matching(text)
    regex_result = regex_extract_fields(text, aliases_path=aliases_path)
    regex = regex_result.fields

    # Symptoms: closed vocabulary AND grounded in explicit text cues.
    allowed_codes = set(SYMPTOM_CODES)
    grounded_symptoms = set(regex.reported_symptoms)
    accepted_symptoms: list[str] = []
    for code in llm_fields.reported_symptoms:
        if code not in allowed_codes:
            errors.append(f"rejected:unsupported_symptom:{code}")
            continue
        if code not in grounded_symptoms:
            errors.append(f"rejected:ungrounded_symptom:{code}")
            continue
        if code not in accepted_symptoms:
            accepted_symptoms.append(code)
    accepted_symptoms.sort(key=SYMPTOM_CODES.index)

    # Age: accept only when matching the explicit regex-extracted age.
    age_years: int | None = regex.age_years
    if llm_fields.age_years is not None:
        if regex.age_years is None:
            errors.append("rejected:ungrounded_age_years")
        elif llm_fields.age_years != regex.age_years:
            errors.append("conflict:age_years")
    else:
        age_years = regex.age_years

    # Location: regex alias lookup is authoritative; LLM may supply an explicit
    # non-alias location text only when it literally appears in the source text.
    aliases = load_location_aliases(aliases_path or DEFAULT_ALIASES_PATH)
    location_text: str | None = regex.location_text
    location_node_id: str | None = regex.location_node_id
    if llm_fields.location_node_id is not None:
        errors.append("rejected:llm_location_node_id")
    if llm_fields.location_text is not None:
        llm_location = llm_fields.location_text.strip()
        llm_location_norm = normalize_for_matching(llm_location)
        if regex.location_text is not None:
            if llm_location_norm != normalize_for_matching(regex.location_text):
                errors.append("conflict:location_text")
        elif llm_location_norm and llm_location_norm in normalized_source:
            location_text = llm_location
            mapped = aliases.get(llm_location_norm)
            location_node_id = mapped[0] if mapped is not None else None
        else:
            errors.append("rejected:ungrounded_location_text")

    # Consciousness: regex explicit state is authoritative; reject unsupported.
    consciousness = regex.consciousness
    if llm_fields.consciousness is not Consciousness.UNKNOWN:
        if regex.consciousness is Consciousness.UNKNOWN:
            errors.append("rejected:ungrounded_consciousness")
        elif llm_fields.consciousness is not regex.consciousness:
            errors.append("conflict:consciousness")
            if llm_fields.consciousness is Consciousness.UNCONSCIOUS:
                errors.append("rejected:conflict_escalates_consciousness")

    # Breathing: regex explicit state is authoritative; reject unsupported.
    breathing = regex.breathing
    if llm_fields.breathing is not Breathing.UNKNOWN:
        if regex.breathing is Breathing.UNKNOWN:
            errors.append("rejected:ungrounded_breathing")
        elif llm_fields.breathing is not regex.breathing:
            errors.append("conflict:breathing")

    fields = PatientFields(
        location_text=location_text,
        location_node_id=location_node_id,
        reported_symptoms=accepted_symptoms,
        age_years=age_years,
        consciousness=consciousness,
        breathing=breathing,
        extraction_method=ExtractionMethod.LLM,
        confidence=None,
    )
    return fields, _dedupe(errors + list(regex_result.errors))


class LLMExtractor:
    """Provider-neutral LLM extractor returning validated ``PatientFields``."""

    def __init__(
        self, llm_client: LLMClient, *, aliases_path: Path | None = None
    ) -> None:
        self._llm_client = llm_client
        self._aliases_path = aliases_path

    def extract(self, text: str) -> ExtractionResult:
        """Run the LLM and accept only source-grounded structured fields."""
        if not text.strip():
            fields = PatientFields(extraction_method=ExtractionMethod.LLM)
            return ExtractionResult(
                fields=fields, raw_output=None, errors=["empty_input"]
            )
        raw_model = self._llm_client.complete_json(
            system=EXTRACTION_SYSTEM_PROMPT,
            user=build_extraction_user_prompt(text),
            schema=PatientFields,
        )
        raw_output = raw_model.model_dump(mode="json")
        cleaned, errors = _ground_llm_fields(
            text, raw_model, aliases_path=self._aliases_path
        )
        return ExtractionResult(
            fields=cleaned, raw_output=raw_output, errors=errors
        )


_CONSCIOUSNESS_SEVERITY: dict[Consciousness, int] = {
    Consciousness.UNKNOWN: 0,
    Consciousness.CONSCIOUS: 1,
    Consciousness.UNCONSCIOUS: 2,
}
_BREATHING_SEVERITY: dict[Breathing, int] = {
    Breathing.UNKNOWN: 0,
    Breathing.NORMAL: 1,
    Breathing.DIFFICULT: 2,
    Breathing.ABSENT: 3,
}


def _merge_consciousness(
    regex_value: Consciousness,
    llm_value: Consciousness,
    errors: list[str],
) -> Consciousness:
    if regex_value is Consciousness.UNKNOWN:
        return llm_value
    if llm_value is Consciousness.UNKNOWN or llm_value is regex_value:
        return regex_value
    errors.append("conflict:consciousness")
    return (
        llm_value
        if _CONSCIOUSNESS_SEVERITY[llm_value] > _CONSCIOUSNESS_SEVERITY[regex_value]
        else regex_value
    )


def _merge_breathing(
    regex_value: Breathing, llm_value: Breathing, errors: list[str]
) -> Breathing:
    if regex_value is Breathing.UNKNOWN:
        return llm_value
    if llm_value is Breathing.UNKNOWN or llm_value is regex_value:
        return regex_value
    errors.append("conflict:breathing")
    return (
        llm_value
        if _BREATHING_SEVERITY[llm_value] > _BREATHING_SEVERITY[regex_value]
        else regex_value
    )


def merge_extraction_results(
    regex_result: ExtractionResult,
    llm_result: ExtractionResult,
    *,
    aliases_path: Path | None = None,
) -> ExtractionResult:
    """Merge regex and LLM results with documented conservative precedence.

    Regex explicit values are preserved; LLM values fill only missing regex values
    or increase severity with an explicit conflict error; symptoms are unioned in
    canonical order. Conflicting explicit values are always recorded in ``errors``.
    """
    regex = regex_result.fields
    llm = llm_result.fields
    errors: list[str] = list(regex_result.errors) + list(llm_result.errors)

    location_text = regex.location_text
    location_node_id = regex.location_node_id
    if location_text is None and llm.location_text is not None:
        location_text = llm.location_text
        aliases = load_location_aliases(aliases_path or DEFAULT_ALIASES_PATH)
        mapped = aliases.get(normalize_for_matching(location_text))
        location_node_id = mapped[0] if mapped is not None else llm.location_node_id
    elif (
        location_text is not None
        and llm.location_text is not None
        and normalize_for_matching(location_text)
        != normalize_for_matching(llm.location_text)
    ):
        errors.append("conflict:location_text")
    if (
        location_node_id is not None
        and llm.location_node_id is not None
        and location_node_id != llm.location_node_id
    ):
        errors.append("conflict:location_node_id")

    symptoms = set(regex.reported_symptoms) | set(llm.reported_symptoms)
    ordered_symptoms = [code for code in SYMPTOM_CODES if code in symptoms]

    age_years = regex.age_years
    if age_years is None:
        age_years = llm.age_years
    elif llm.age_years is not None and llm.age_years != age_years:
        errors.append("conflict:age_years")

    consciousness = _merge_consciousness(
        regex.consciousness, llm.consciousness, errors
    )
    breathing = _merge_breathing(regex.breathing, llm.breathing, errors)

    fields = PatientFields(
        location_text=location_text,
        location_node_id=location_node_id,
        reported_symptoms=ordered_symptoms,
        age_years=age_years,
        consciousness=consciousness,
        breathing=breathing,
        extraction_method=ExtractionMethod.HYBRID,
        confidence=None,
    )
    return ExtractionResult(
        fields=fields,
        raw_output={"regex": regex_result.raw_output, "llm": llm_result.raw_output},
        errors=_dedupe(errors),
    )


class HybridExtractor:
    """Regex baseline + validated LLM extraction with deterministic fallback."""

    def __init__(
        self,
        llm_client: LLMClient,
        *,
        regex_extractor: RegexExtractor | None = None,
        aliases_path: Path | None = None,
    ) -> None:
        self._aliases_path = aliases_path
        self._regex_extractor = regex_extractor or RegexExtractor(
            aliases_path=aliases_path
        )
        self._llm_extractor = LLMExtractor(
            llm_client, aliases_path=aliases_path
        )

    def _fallback_result(
        self, regex_result: ExtractionResult, exc: Exception
    ) -> ExtractionResult:
        code = exc.code if isinstance(exc, TriageError) else "unexpected_error"
        fields = regex_result.fields.model_copy(
            update={"extraction_method": ExtractionMethod.HYBRID}
        )
        return ExtractionResult(
            fields=fields,
            raw_output={"regex": regex_result.raw_output, "llm": None},
            errors=_dedupe([*regex_result.errors, f"llm_failed:{code}"]),
        )

    def extract(self, text: str) -> ExtractionResult:
        """Run regex + LLM and merge with deterministic fallback on LLM failure."""
        regex_result = self._regex_extractor.extract(text)
        try:
            llm_result = self._llm_extractor.extract(text)
        except Exception as exc:  # deterministic fallback for any provider failure
            return self._fallback_result(regex_result, exc)
        return merge_extraction_results(
            regex_result, llm_result, aliases_path=self._aliases_path
        )


__all__ = [
    "HybridExtractor",
    "LLMExtractor",
    "_ground_llm_fields",
    "merge_extraction_results",
]
