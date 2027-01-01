"""Tests for persisting recommendation artifacts through the API service."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fakes import build_backend
from triage.core.models import (
    AmbulanceRecommendation,
    ExcludedResource,
    HospitalCandidate,
    HospitalRecommendation,
    RetrievedChunk,
    RouteResult,
)
from triage.rag.embedder import HashFakeEmbedder
from triage.rag.initializer import build_protocol_index, persist_protocol_index
from triage.storage.seed import seed_database

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _prepare_backend(tmp_path: Path) -> tuple[TestClient, object]:
    db_path = tmp_path / "triage.sqlite3"
    seed_database(db_path, DATA_DIR)
    index = build_protocol_index(
        corpus_dir=DATA_DIR / "protocols",
        embedder=HashFakeEmbedder(dim=64),
        include_drafts=True,
    )
    persist_protocol_index(db_path, index)
    chunk = index.chunks[0]
    route = RouteResult(
        found=True,
        path_node_ids=["mirpur_1", "mirpur_10"],
        cost_min=4.5,
        distance_km=2.2,
        explored_nodes=3,
        runtime_ms=0.5,
    )
    dijkstra_route = RouteResult(
        found=True,
        path_node_ids=["mirpur_1", "mirpur_10"],
        cost_min=4.5,
        distance_km=2.2,
        explored_nodes=4,
        runtime_ms=0.7,
    )
    ambulance = AmbulanceRecommendation(
        selected_ambulance_id="amb-001",
        selected_route=route,
        dijkstra_route=dijkstra_route,
        candidates=["amb-001"],
        excluded=[ExcludedResource(resource_id="amb-006", reason="status is busy")],
    )
    hospitals = HospitalRecommendation(
        required_facilities=["er_basic"],
        ranked=[
            HospitalCandidate(
                hospital_id="hosp-001",
                name="Synthetic Mirpur General Hospital",
                rank=1,
                estimated_cost_min=4.5,
                route=route,
                reasons=["open", "route reachable"],
            )
        ],
        excluded=[
            ExcludedResource(
                resource_id="hosp-003",
                reason="hospital status is diversion",
            )
        ],
    )
    backend = build_backend(
        tmp_path,
        sources=[
            RetrievedChunk(
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                title=chunk.title,
                source_name=chunk.source_name,
                section_path=chunk.section_path,
                text=chunk.text,
                similarity=0.82,
                rank=1,
            )
        ],
        ambulance=ambulance,
        hospitals=hospitals,
    )
    return TestClient(backend.app), backend


def test_text_submission_persists_sources_hospitals_and_routes(tmp_path: Path) -> None:
    """POST /api/emergency/text stores citations, hospital entries and routes."""
    client, backend = _prepare_backend(tmp_path)
    with client:
        response = client.post(
            "/api/emergency/text",
            json={"text": "Mirpur 10 chest pain", "operator_id": "op-1"},
        )
        assert response.status_code == 201, response.text
        case_id = str(response.json()["case_id"])
        detail = client.get(f"/api/emergency/{case_id}")
        assert detail.status_code == 200
        body = detail.json()
    assert len(body["sources"]) == 1
    assert body["sources"][0]["chunk_id"]
    assert body["sources"][0]["rank"] == 1
    hospital_ids = {entry["hospital_id"]: entry for entry in body["hospital_entries"]}
    assert hospital_ids["hosp-001"]["eligible"] is True
    assert hospital_ids["hosp-001"]["rank"] == 1
    assert hospital_ids["hosp-001"]["estimated_cost_min"] == pytest.approx(4.5)
    assert hospital_ids["hosp-003"]["eligible"] is False
    assert hospital_ids["hosp-003"]["reason"] == "hospital status is diversion"
    algorithms = {route["algorithm"] for route in body["routes"]}
    assert algorithms == {"astar", "dijkstra"}
    assert all(route["ambulance_id"] == "amb-001" for route in body["routes"])
    assert all(route["result"]["found"] is True for route in body["routes"])
    assert backend.recommendations.get_latest_for_case(case_id) is not None  # type: ignore[attr-defined]


def test_recompute_persists_new_recommendation_artifacts(tmp_path: Path) -> None:
    """POST /api/recommendations refreshes stored recommendation artifact rows."""
    client, _backend = _prepare_backend(tmp_path)
    with client:
        created = client.post(
            "/api/emergency/text",
            json={"text": "Mirpur 10 chest pain", "operator_id": "op-1"},
        )
        case_id = str(created.json()["case_id"])
        recomputed = client.post(
            "/api/recommendations",
            json={"case_id": case_id},
        )
        assert recomputed.status_code == 200, recomputed.text
        detail = client.get(f"/api/emergency/{case_id}").json()
    latest_recommendation_id = detail["recommendation"]["recommendation_id"]
    assert len(detail["sources"]) >= 1
    assert all(entry["hospital_id"] for entry in detail["hospital_entries"])
    assert {route["algorithm"] for route in detail["routes"]} == {
        "astar",
        "dijkstra",
    }
    assert latest_recommendation_id
