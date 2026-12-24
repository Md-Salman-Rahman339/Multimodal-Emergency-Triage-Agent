"""API tests for simulated resource listings and stored case detail data."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from fakes import TestBackend
from triage.core.enums import (
    Algorithm,
    AmbulanceStatus,
    HospitalStatus,
    VehicleType,
)
from triage.core.models import (
    AmbulanceInfo,
    HospitalInfo,
    RouteResult,
)
from triage.storage.db import connect, transaction
from triage.storage.repository import (
    ProtocolChunkRecord,
    ProtocolDocumentRecord,
    RecommendationHospitalRecord,
    RecommendationSourceRecord,
    SQLiteProtocolRepository,
)

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)


def _insert_nodes(backend: TestBackend) -> None:
    connection = connect(backend.settings.db_path)
    try:
        with transaction(connection):
            connection.executemany(
                """
                INSERT INTO road_nodes (node_id, name, area, latitude, longitude)
                VALUES (?, ?, 'Synthetic', 23.8, 90.36)
                """,
                [("n1", "Synthetic Node 1"), ("n2", "Synthetic Node 2")],
            )
    finally:
        connection.close()


def _insert_resources(backend: TestBackend) -> None:
    _insert_nodes(backend)
    backend.ambulances.upsert(
        AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="AMB-001",
            status=AmbulanceStatus.AVAILABLE,
            node_id="n1",
            vehicle_type=VehicleType.ADVANCED,
            crew_count=3,
            speed_kmph=42.5,
            equipment=["oxygen"],
            fuel_pct=80,
        )
    )
    backend.ambulances.upsert(
        AmbulanceInfo(
            ambulance_id="amb-002",
            call_sign="AMB-002",
            status=AmbulanceStatus.BUSY,
            node_id="n2",
            vehicle_type=VehicleType.BASIC,
            crew_count=2,
            speed_kmph=35.0,
            equipment=[],
            fuel_pct=50,
        )
    )
    backend.hospitals.upsert(
        HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="n2",
            ed_active=True,
            capacity=12,
            ed_beds_free=5,
            status=HospitalStatus.OPEN,
            facilities={"er_basic": True, "cardiac_care": False},
        )
    )


def test_list_ambulances_and_filtering(
    client: TestClient, backend: TestBackend
) -> None:
    _insert_resources(backend)

    all_response = client.get("/api/ambulances")
    assert all_response.status_code == 200
    body = all_response.json()
    assert body["synthetic"] is True
    assert [item["ambulance_id"] for item in body["ambulances"]] == [
        "amb-001",
        "amb-002",
    ]
    assert all(item["ambulance_id"] != "amb-busy" for item in body["ambulances"])

    available = client.get("/api/ambulances", params={"status": "available"})
    assert available.status_code == 200
    assert [item["ambulance_id"] for item in available.json()["ambulances"]] == [
        "amb-001"
    ]

    invalid = client.get("/api/ambulances", params={"status": "flying"})
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "validation_error"


def test_list_hospitals_includes_facilities(
    client: TestClient, backend: TestBackend
) -> None:
    _insert_resources(backend)

    response = client.get("/api/hospitals")

    assert response.status_code == 200
    body = response.json()
    assert body["synthetic"] is True
    assert len(body["hospitals"]) == 1
    hospital = body["hospitals"][0]
    assert hospital["hospital_id"] == "hosp-001"
    assert hospital["facilities"] == {
        "er_basic": True,
        "cardiac_care": False,
    }


def test_case_detail_includes_stored_sources_rankings_and_routes(
    client: TestClient, backend: TestBackend
) -> None:
    _insert_resources(backend)
    created = client.post(
        "/api/emergency/text",
        json={"text": "Synthetic case detail test description."},
    )
    assert created.status_code == 201
    case_id = str(created.json()["case_id"])
    recommendation = backend.recommendations.get_latest_for_case(case_id)
    assert recommendation is not None

    protocol_repo = SQLiteProtocolRepository(backend.settings.db_path)
    protocol_repo.upsert_document(
        ProtocolDocumentRecord(
            doc_id="doc-001",
            title="Synthetic Protocol",
            source_name="Synthetic corpus",
            source_url=None,
            approval_status="approved",
            checksum="abc123",
            added_at=NOW,
        )
    )
    protocol_repo.upsert_chunk(
        ProtocolChunkRecord(
            chunk_id="doc-001::c1",
            doc_id="doc-001",
            chunk_index=0,
            text="Synthetic chunk.",
            token_count=2,
        )
    )
    backend.recommendations.save_sources(
        [
            RecommendationSourceRecord(
                recommendation_id=recommendation.recommendation_id,
                chunk_id="doc-001::c1",
                similarity_score=0.87,
                rank=1,
                cited_text="Synthetic chunk.",
            )
        ]
    )
    backend.recommendations.save_hospitals(
        [
            RecommendationHospitalRecord(
                recommendation_id=recommendation.recommendation_id,
                hospital_id="hosp-001",
                rank=1,
                estimated_cost_min=9.2,
                eligible=True,
            )
        ]
    )
    backend.routes.save(
        case_id=case_id,
        algorithm=Algorithm.ASTAR,
        origin_node_id="n1",
        destination_node_id="n2",
        result=RouteResult(
            found=True,
            path_node_ids=["n1", "n2"],
            cost_min=6.5,
            distance_km=2.4,
            explored_nodes=2,
            runtime_ms=0.2,
        ),
        ambulance_id="amb-001",
    )

    detail = client.get(f"/api/emergency/{case_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["sources"] == [
        {
            "chunk_id": "doc-001::c1",
            "similarity_score": 0.87,
            "rank": 1,
            "cited_text": "Synthetic chunk.",
        }
    ]
    assert body["hospital_entries"][0]["hospital_id"] == "hosp-001"
    assert body["hospital_entries"][0]["eligible"] is True
    assert body["routes"][0]["algorithm"] == "astar"
    assert body["routes"][0]["result"]["found"] is True
    assert body["routes"][0]["ambulance_id"] == "amb-001"
