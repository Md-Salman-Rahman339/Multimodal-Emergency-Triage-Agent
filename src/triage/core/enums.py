"""Shared enumerations used across triage contracts and modules.

The values mirror `docs/INTERFACE_AGREEMENT.md` and the database constraints in
`docs/07_DATABASE_DESIGN.md`. Enum values are the canonical wire/JSON strings.
"""

from __future__ import annotations

from enum import Enum


class InputType(str, Enum):
    """Kind of operator input that created a case."""

    TEXT = "text"
    AUDIO = "audio"


class CaseStatus(str, Enum):
    """Lifecycle state of an emergency case."""

    RECEIVED = "received"
    PROCESSING = "processing"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    FAILED = "failed"


class Consciousness(str, Enum):
    """Reported consciousness state; unknown is preserved, never guessed."""

    CONSCIOUS = "conscious"
    UNCONSCIOUS = "unconscious"
    UNKNOWN = "unknown"


class Breathing(str, Enum):
    """Reported breathing state; unknown is preserved, never guessed."""

    NORMAL = "normal"
    DIFFICULT = "difficult"
    ABSENT = "absent"
    UNKNOWN = "unknown"


class ExtractionMethod(str, Enum):
    """Method that produced the current structured patient fields."""

    REGEX = "regex"
    LLM = "llm"
    HYBRID = "hybrid"
    OPERATOR = "operator"


class ReviewDecision(str, Enum):
    """Human operator decision for a pending recommendation."""

    APPROVED = "approved"
    REJECTED = "rejected"


class Algorithm(str, Enum):
    """Algorithm used to compute a route."""

    ASTAR = "astar"
    DIJKSTRA = "dijkstra"


class AmbulanceStatus(str, Enum):
    """Simulated ambulance availability state."""

    AVAILABLE = "available"
    BUSY = "busy"
    OFFLINE = "offline"
    MAINTENANCE = "maintenance"


class HospitalStatus(str, Enum):
    """Simulated hospital operating state."""

    OPEN = "open"
    DIVERSION = "diversion"
    CLOSED = "closed"


class RecommendationStatus(str, Enum):
    """Persisted recommendation lifecycle state."""

    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class VehicleType(str, Enum):
    """Simulated ambulance vehicle capability class."""

    BASIC = "basic"
    ADVANCED = "advanced"
    CARDIAC = "cardiac"


__all__ = [
    "Algorithm",
    "AmbulanceStatus",
    "Breathing",
    "CaseStatus",
    "Consciousness",
    "ExtractionMethod",
    "HospitalStatus",
    "InputType",
    "RecommendationStatus",
    "ReviewDecision",
    "VehicleType",
]
