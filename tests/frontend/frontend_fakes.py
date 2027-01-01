"""Deterministic in-memory fake API client for Streamlit page tests.

This module lives under ``tests/`` and is never imported by application code.
It returns synthetic responses shaped like the FastAPI backend contracts and
records every call so UI tests can assert that pages use the API correctly.
"""

from __future__ import annotations

import copy
from typing import Any
from uuid import uuid4

from app.utils.clients import APIError

_FIXED_CREATED_AT = "2027-01-01T00:00:00Z"
_FIXED_UPDATED_AT = "2027-01-01T00:05:00Z"


def _missing_fields(fields: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    if fields.get("location_text") is None and fields.get("location_node_id") is None:
        missing.append("location")
    if not fields.get("reported_symptoms"):
        missing.append("reported_symptoms")
    if fields.get("age_years") is None:
        missing.append("age_years")
    if fields.get("consciousness", "unknown") == "unknown":
        missing.append("consciousness")
    if fields.get("breathing", "unknown") == "unknown":
        missing.append("breathing")
    return missing


def _route(
    *,
    route_id: str,
    case_id: str,
    algorithm: str,
    ambulance_id: str | None,
    destination: str = "mirpur_10",
    cost_min: float = 4.2,
    explored_nodes: int = 3,
    runtime_ms: float = 0.5,
) -> dict[str, Any]:
    return {
        "route_id": route_id,
        "case_id": case_id,
        "algorithm": algorithm,
        "origin_node_id": "mirpur_1",
        "destination_node_id": destination,
        "ambulance_id": ambulance_id,
        "result": {
            "found": True,
            "path_node_ids": ["mirpur_1", "mirpur_6", "mirpur_10"],
            "cost_min": cost_min,
            "distance_km": 2.1,
            "explored_nodes": explored_nodes,
            "runtime_ms": runtime_ms,
        },
    }


def _route_result(cost_min: float = 4.2, explored: int = 3) -> dict[str, Any]:
    return {
        "found": True,
        "path_node_ids": ["mirpur_1", "mirpur_6", "mirpur_10"],
        "cost_min": cost_min,
        "distance_km": 2.1,
        "explored_nodes": explored,
        "runtime_ms": 0.5,
    }


class FakeTriageAPI:
    """Offline fake implementing the frontend ``TriageAPI`` protocol."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, ...]] = []
        self.cases: dict[str, dict[str, Any]] = {}
        self.ambulances: list[dict[str, Any]] = [
            {
                "ambulance_id": "amb-001",
                "call_sign": "SYN-ALPHA",
                "status": "available",
                "node_id": "mirpur_1",
                "vehicle_type": "advanced",
                "crew_count": 3,
                "speed_kmph": 45.0,
                "equipment": ["oxygen", "defibrillator"],
                "fuel_pct": 82,
            },
            {
                "ambulance_id": "amb-002",
                "call_sign": "SYN-BRAVO",
                "status": "busy",
                "node_id": "mirpur_2",
                "vehicle_type": "basic",
                "crew_count": 2,
                "speed_kmph": 38.0,
                "equipment": ["oxygen"],
                "fuel_pct": 55,
            },
            {
                "ambulance_id": "amb-003",
                "call_sign": "SYN-CHARLIE",
                "status": "offline",
                "node_id": "banani",
                "vehicle_type": "cardiac",
                "crew_count": 0,
                "speed_kmph": 50.0,
                "equipment": ["defibrillator"],
                "fuel_pct": 20,
            },
        ]
        self.hospitals: list[dict[str, Any]] = [
            {
                "hospital_id": "hosp-001",
                "name": "Synthetic Mirpur General Hospital",
                "node_id": "mirpur_11",
                "ed_active": True,
                "capacity": 20,
                "ed_beds_free": 6,
                "status": "open",
                "facilities": {
                    "er_basic": True,
                    "cardiac_care": True,
                    "trauma": True,
                    "burn_unit": False,
                },
                "latitude": 23.8185,
                "longitude": 90.3698,
                "notes": "Synthetic open hospital.",
            },
            {
                "hospital_id": "hosp-002",
                "name": "Synthetic Central Trauma Center",
                "node_id": "shahbagh",
                "ed_active": True,
                "capacity": 30,
                "ed_beds_free": 8,
                "status": "open",
                "facilities": {
                    "er_basic": True,
                    "trauma": True,
                    "burn_unit": True,
                },
                "latitude": 23.7387,
                "longitude": 90.3958,
                "notes": "Synthetic open hospital.",
            },
            {
                "hospital_id": "hosp-003",
                "name": "Synthetic Banani Cardiac Clinic",
                "node_id": "banani",
                "ed_active": True,
                "capacity": 12,
                "ed_beds_free": 0,
                "status": "diversion",
                "facilities": {"er_basic": True, "cardiac_care": True},
                "latitude": None,
                "longitude": None,
                "notes": "Synthetic facility on diversion.",
            },
        ]
        self.evaluation_summary_payload: dict[str, Any] = {
            "status": "not_measured",
            "metrics": None,
            "message": "No evaluation run has been recorded.",
        }
        self.next_case_number = 1

    def _record(self, *parts: str) -> None:
        self.calls.append(parts)

    def _default_fields(self) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "location_text": "Mirpur 10",
            "location_node_id": "mirpur_10",
            "reported_symptoms": ["chest_pain"],
            "age_years": 45,
            "consciousness": "conscious",
            "breathing": "unknown",
            "extraction_method": "regex",
            "confidence": 0.6,
        }
        fields["missing_fields"] = _missing_fields(fields)
        return fields

    def _default_ambulance_recommendation(self) -> dict[str, Any]:
        return {
            "selected_ambulance_id": "amb-001",
            "selected_route": _route_result(),
            "dijkstra_route": _route_result(explored=4),
            "candidates": ["amb-001"],
            "excluded": [{"resource_id": "amb-002", "reason": "status is busy"}],
        }

    def _default_hospital_recommendation(self) -> dict[str, Any]:
        return {
            "required_facilities": ["er_basic"],
            "ranked": [
                {
                    "hospital_id": "hosp-001",
                    "name": "Synthetic Mirpur General Hospital",
                    "rank": 1,
                    "estimated_cost_min": 3.5,
                    "route": _route_result(cost_min=3.5),
                    "reasons": ["Open, ED active, required facilities available."],
                },
                {
                    "hospital_id": "hosp-002",
                    "name": "Synthetic Central Trauma Center",
                    "rank": 2,
                    "estimated_cost_min": 5.2,
                    "route": _route_result(cost_min=5.2),
                    "reasons": [],
                },
            ],
            "excluded": [
                {"resource_id": "hosp-003", "reason": "Hospital is on diversion"}
            ],
        }

    def _audit_events(self, case_id: str) -> list[dict[str, Any]]:
        return [
            {
                "audit_id": f"audit-{case_id}-1",
                "case_id": case_id,
                "seq": 1,
                "event_type": "case_received",
                "actor": "system",
                "payload": {"synthetic": True},
                "correlation_id": "fake-cid",
                "created_at": _FIXED_CREATED_AT,
            },
            {
                "audit_id": f"audit-{case_id}-2",
                "case_id": case_id,
                "seq": 2,
                "event_type": "recommendation_created",
                "actor": "agent",
                "payload": {"synthetic": True},
                "correlation_id": None,
                "created_at": _FIXED_UPDATED_AT,
            },
        ]

    def _create_case(self, input_type: str, text: str | None = None) -> dict[str, Any]:
        case_id = f"case-{self.next_case_number}"
        self.next_case_number += 1
        fields = self._default_fields()
        case = {
            "case_id": case_id,
            "input_type": input_type,
            "status": "pending_review",
            "raw_text": text,
            "audio_ref": None,
            "transcript": "Synthetic transcript." if input_type == "audio" else None,
            "transcript_edited": None,
            "patient_fields": fields,
            "asr_metadata": (
                {"model_name": "fake-asr", "language": "bn"}
                if input_type == "audio"
                else None
            ),
            "created_at": _FIXED_CREATED_AT,
            "updated_at": _FIXED_UPDATED_AT,
        }
        detail = {
            "case": case,
            "recommendation": {
                "recommendation_id": f"rec-{case_id}",
                "case_id": case_id,
                "status": "pending_review",
                "summary": "Synthetic fake recommendation draft.",
                "selected_ambulance_id": "amb-001",
                "selected_hospital_id": "hosp-001",
                "reasons": ["deterministic fake tool result"],
                "flags": ["requires_review"],
                "model_info": {"mode": "fake"},
                "created_at": _FIXED_CREATED_AT,
                "updated_at": _FIXED_UPDATED_AT,
            },
            "sources": [
                {
                    "chunk_id": "doc-001::c0001",
                    "similarity_score": 0.82,
                    "rank": 1,
                    "cited_text": "Synthetic protocol excerpt for academic simulation.",
                }
            ],
            "hospital_entries": [
                {
                    "hospital_id": "hosp-001",
                    "rank": 1,
                    "estimated_cost_min": 3.5,
                    "eligible": True,
                    "reason": "Open, ED active, required facilities available.",
                },
                {
                    "hospital_id": "hosp-002",
                    "rank": 2,
                    "estimated_cost_min": 5.2,
                    "eligible": True,
                    "reason": None,
                },
                {
                    "hospital_id": "hosp-003",
                    "rank": 3,
                    "estimated_cost_min": None,
                    "eligible": False,
                    "reason": "Hospital is on diversion",
                },
            ],
            "routes": [
                _route(
                    route_id=f"route-{case_id}-astar",
                    case_id=case_id,
                    algorithm="astar",
                    ambulance_id="amb-001",
                    explored_nodes=3,
                    runtime_ms=0.5,
                ),
                _route(
                    route_id=f"route-{case_id}-dijkstra",
                    case_id=case_id,
                    algorithm="dijkstra",
                    ambulance_id="amb-001",
                    explored_nodes=4,
                    runtime_ms=0.7,
                ),
            ],
            "review": None,
            "audit_events": self._audit_events(case_id),
            "flags": ["requires_review"],
            "missing_fields": fields["missing_fields"],
            "requires_human_review": True,
            "disclaimer": "Academic simulation only. Not for real emergencies.",
        }
        self.cases[case_id] = detail
        return detail

    def _result_from_detail(self, detail: dict[str, Any]) -> dict[str, Any]:
        case = detail["case"]
        fields = case.get("patient_fields")
        return {
            "case_id": case["case_id"],
            "status": case["status"],
            "input_type": case["input_type"],
            "transcript": case.get("transcript"),
            "transcript_edited": case.get("transcript_edited"),
            "asr_metadata": case.get("asr_metadata"),
            "patient_fields": copy.deepcopy(fields),
            "missing_fields": list(fields.get("missing_fields", []))
            if isinstance(fields, dict)
            else [],
            "retrieved_sources": copy.deepcopy(detail.get("sources", [])),
            "ambulance_recommendation": copy.deepcopy(
                self._default_ambulance_recommendation()
            ),
            "hospital_recommendation": copy.deepcopy(
                self._default_hospital_recommendation()
            ),
            "flags": list(detail.get("flags", [])),
            "requires_human_review": case["status"] == "pending_review",
            "disclaimer": "Academic simulation only. Not for real emergencies.",
            "audit_events": copy.deepcopy(detail.get("audit_events", [])),
        }

    def _require_case(self, case_id: str) -> dict[str, Any]:
        detail = self.cases.get(case_id)
        if detail is None:
            raise APIError(
                status_code=404,
                code="not_found",
                message=f"Case '{case_id}' not found",
                correlation_id="fake-cid",
            )
        return detail

    def post_text(self, text: str, operator_id: str | None = None) -> dict[str, Any]:
        self._record("post_text", text, operator_id or "")
        detail = self._create_case("text", text)
        return self._result_from_detail(detail)

    def post_audio(
        self,
        file_bytes: bytes,
        filename: str,
        operator_id: str | None = None,
        language: str = "bn",
    ) -> dict[str, Any]:
        self._record(
            "post_audio", filename, str(len(file_bytes)), language, operator_id or ""
        )
        detail = self._create_case("audio")
        return self._result_from_detail(detail)

    def get_case(self, case_id: str) -> dict[str, Any]:
        self._record("get_case", case_id)
        return copy.deepcopy(self._require_case(case_id))

    def update_transcript(
        self,
        case_id: str,
        transcript_edited: str,
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        self._record("update_transcript", case_id, transcript_edited, operator_id or "")
        detail = self._require_case(case_id)
        if detail["case"]["status"] in {"approved", "rejected", "failed"}:
            raise APIError(
                status_code=409,
                code="conflict",
                message="Case is terminal and cannot be edited",
                correlation_id="fake-cid",
            )
        detail["case"]["transcript_edited"] = transcript_edited
        detail["audit_events"] = [
            *detail["audit_events"],
            {
                "audit_id": f"audit-{case_id}-transcript",
                "case_id": case_id,
                "seq": len(detail["audit_events"]) + 1,
                "event_type": "transcript_edited",
                "actor": f"operator:{operator_id or 'operator'}",
                "payload": {"transcript_length": len(transcript_edited)},
                "correlation_id": "fake-cid",
                "created_at": _FIXED_UPDATED_AT,
            },
        ]
        return self._result_from_detail(detail)

    def update_fields(
        self,
        case_id: str,
        updates: dict[str, Any],
        operator_id: str | None = None,
    ) -> dict[str, Any]:
        self._record("update_fields", case_id, str(sorted(updates)), operator_id or "")
        detail = self._require_case(case_id)
        if detail["case"]["status"] in {"approved", "rejected", "failed"}:
            raise APIError(
                status_code=409,
                code="conflict",
                message="Case is terminal and cannot be edited",
                correlation_id="fake-cid",
            )
        if not updates:
            raise APIError(
                status_code=422,
                code="validation_error",
                message="Request validation failed.",
                details=[
                    {
                        "field": "request",
                        "reason": "at least one field must be supplied",
                    }
                ],
                correlation_id="fake-cid",
            )
        fields = detail["case"].get("patient_fields") or self._default_fields()
        merged = dict(fields)
        for key, value in updates.items():
            merged[key] = value
        merged["extraction_method"] = "operator"
        merged["missing_fields"] = _missing_fields(merged)
        detail["case"]["patient_fields"] = merged
        detail["missing_fields"] = merged["missing_fields"]
        detail["audit_events"] = [
            *detail["audit_events"],
            {
                "audit_id": f"audit-{case_id}-fields",
                "case_id": case_id,
                "seq": len(detail["audit_events"]) + 1,
                "event_type": "fields_updated",
                "actor": f"operator:{operator_id or 'operator'}",
                "payload": {"missing_fields": merged["missing_fields"]},
                "correlation_id": "fake-cid",
                "created_at": _FIXED_UPDATED_AT,
            },
        ]
        return self._result_from_detail(detail)

    def list_ambulances(self, status: str | None = None) -> dict[str, Any]:
        self._record("list_ambulances", status or "")
        entries = [
            copy.deepcopy(item)
            for item in self.ambulances
            if status is None or item["status"] == status
        ]
        return {"ambulances": entries, "synthetic": True}

    def list_hospitals(self) -> dict[str, Any]:
        self._record("list_hospitals")
        return {"hospitals": copy.deepcopy(self.hospitals), "synthetic": True}

    def post_recommendation(self, case_id: str) -> dict[str, Any]:
        self._record("post_recommendation", case_id)
        detail = self._require_case(case_id)
        if detail["case"]["status"] in {"approved", "rejected", "failed"}:
            raise APIError(
                status_code=409,
                code="conflict",
                message="Case is terminal and cannot be recomputed",
                correlation_id="fake-cid",
            )
        detail["recommendation"]["summary"] = (
            "Synthetic fake recommendation draft (recomputed)."
        )
        return self._result_from_detail(detail)

    def _record_decision(
        self,
        case_id: str,
        decision: str,
        reviewer: str,
        notes: str | None,
    ) -> dict[str, Any]:
        detail = self._require_case(case_id)
        if detail["case"]["status"] != "pending_review" or detail.get("review"):
            raise APIError(
                status_code=409,
                code="conflict",
                message="Only pending_review cases without a decision can be reviewed",
                correlation_id="fake-cid",
            )
        status = "approved" if decision == "approved" else "rejected"
        review = {
            "review_id": f"review-{case_id}",
            "case_id": case_id,
            "decision": decision,
            "reviewer": reviewer,
            "notes": notes,
            "decided_at": _FIXED_UPDATED_AT,
        }
        detail["case"]["status"] = status
        detail["recommendation"]["status"] = status
        detail["review"] = review
        detail["requires_human_review"] = False
        return {"case_id": case_id, "status": status, "review": review}

    def approve(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        self._record("approve", case_id, reviewer, notes or "")
        return self._record_decision(case_id, "approved", reviewer, notes)

    def reject(
        self,
        case_id: str,
        reviewer: str,
        notes: str | None = None,
    ) -> dict[str, Any]:
        self._record("reject", case_id, reviewer, notes or "")
        return self._record_decision(case_id, "rejected", reviewer, notes)

    def audit_logs(
        self,
        case_id: str | None = None,
        event_type: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        self._record("audit_logs", case_id or "", event_type or "", str(limit))
        events: list[dict[str, Any]] = []
        for detail in self.cases.values():
            for event in detail.get("audit_events", []):
                if case_id is not None and event.get("case_id") != case_id:
                    continue
                if event_type is not None and event.get("event_type") != event_type:
                    continue
                events.append(copy.deepcopy(event))
        return {"events": events[:limit]}

    def evaluation_summary(self) -> dict[str, Any]:
        self._record("evaluation_summary")
        return copy.deepcopy(self.evaluation_summary_payload)

    def health(self) -> dict[str, Any]:
        self._record("health")
        return {"status": "ok", "db": "ok", "index_loaded": True}

    def new_case_id(self) -> str:
        return f"case-{self.next_case_number}"

    def add_failed_case(self, status: str = "failed") -> str:
        case_id = f"case-{uuid4().hex[:8]}"
        detail = self._create_case("text", "Synthetic failed case")
        detail["case"]["case_id"] = case_id
        detail["case"]["status"] = status
        detail["recommendation"]["case_id"] = case_id
        detail["review"] = None
        self.cases[case_id] = detail
        self.next_case_number += 1
        return case_id


__all__ = ["FakeTriageAPI"]
