"""Shared service protocols injected into the API and orchestration layers."""

from __future__ import annotations

from typing import Protocol

from triage.core.models import CaseRecord, OrchestrationResult


class Orchestrator(Protocol):
    """Bounded pipeline coordinator implemented by Member 3."""

    def process(self, case: CaseRecord) -> OrchestrationResult:
        """Run the pipeline for a newly created case."""
        ...

    def recompute(self, case_id: str) -> OrchestrationResult:
        """Recompute fields/recommendation for an existing case."""
        ...


__all__ = ["Orchestrator"]
