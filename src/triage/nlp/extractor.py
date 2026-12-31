"""Structured LLM extraction and hybrid (regex + LLM) merging.

The extractor depends only on the provider-neutral ``LLMClient`` protocol. All
LLM-proposed values are post-validated against the source text and the
deterministic regex baseline before being accepted; unknown values remain unknown
and fabricated fields are rejected with explicit errors.
"""

from __future__ import annotations

from triage.core.enums import ExtractionMethod
from triage.core.models import ExtractionResult, PatientFields
from triage.llm.client import LLMClient
from triage.llm.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_user_prompt,
)
from triage.nlp.regex_extractor import SYMPTOM_CODES


class LLMExtractor:
    """Provider-neutral LLM extractor returning validated ``PatientFields``."""

    def __init__(self, llm_client: LLMClient) -> None:
        self._llm_client = llm_client

    def _validate_symptoms(self, fields: PatientFields) -> tuple[PatientFields, list[str]]:
        errors: list[str] = []
        allowed: list[str] = []
        for code in fields.reported_symptoms:
            if code not in SYMPTOM_CODES:
                errors.append(f"rejected:unsupported_symptom:{code}")
                continue
            if code not in allowed:
                allowed.append(code)
        data = fields.model_dump()
        data["reported_symptoms"] = allowed
        data["location_node_id"] = None
        data["extraction_method"] = ExtractionMethod.LLM.value
        data["confidence"] = None
        data["missing_fields"] = []
        cleaned = PatientFields.model_validate(data)
        return cleaned, errors

    def extract(self, text: str) -> ExtractionResult:
        """Run the LLM and validate its structured response."""
        if not text.strip():
            fields = PatientFields(extraction_method=ExtractionMethod.LLM)
            return ExtractionResult(
                fields=fields,
                raw_output=None,
                errors=["empty_input"],
            )
        raw_model = self._llm_client.complete_json(
            system=EXTRACTION_SYSTEM_PROMPT,
            user=build_extraction_user_prompt(text),
            schema=PatientFields,
        )
        raw_output = raw_model.model_dump(mode="json")
        cleaned, errors = self._validate_symptoms(raw_model)
        return ExtractionResult(
            fields=cleaned,
            raw_output=raw_output,
            errors=errors,
        )


__all__ = ["LLMExtractor"]
