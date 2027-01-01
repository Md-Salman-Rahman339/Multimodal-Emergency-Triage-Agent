"""Integration tests for the default application wired to the real runtime."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from triage.bootstrap import build_default_application
from triage.config.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"


def _settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        db_path=tmp_path / "default_app.sqlite3",
        data_dir=DATA_DIR,
        embedding_backend="hash",
        protocol_include_drafts=True,
        auto_seed_data=True,
        top_k=4,
    )


def test_default_app_health_reports_loaded_index_and_seeded_resources(
    tmp_path: Path,
) -> None:
    app = build_default_application(\n        _settings(tmp_path),\n        experiments_dir=tmp_path / "empty-experiments",\n    )
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json() == {
            "status": "ok",
            "db": "ok",
            "index_loaded": True,
        }
        ambulances = client.get("/api/ambulances").json()
        hospitals = client.get("/api/hospitals").json()
        assert len(ambulances["ambulances"]) == 8
        assert len(hospitals["hospitals"]) == 5
        assert ambulances["synthetic"] is True
        assert hospitals["synthetic"] is True
        summary = client.get("/api/evaluation/summary").json()
        assert summary["status"] == "not_measured"


def test_default_app_runs_real_text_pipeline_and_persists_detail(
    tmp_path: Path,
) -> None:
    app = build_default_application(\n        _settings(tmp_path),\n        experiments_dir=tmp_path / "empty-experiments",\n    )
    with TestClient(app) as client:
        response = client.post(
            "/api/emergency/text",
            json={
                "text": "মিরপুর ১০ এ একজন ৬৫ বছরের মানুষের বুকে ব্যথা হচ্ছে।",
                "operator_id": "op-demo",
            },
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "pending_review"
        assert body["patient_fields"]["location_node_id"] == "mirpur_10"
        assert body["patient_fields"]["age_years"] == 65
        assert "chest_pain" in body["patient_fields"]["reported_symptoms"]
        assert body["retrieved_sources"]
        assert body["ambulance_recommendation"]["selected_ambulance_id"]
        assert body["hospital_recommendation"]["ranked"]
        assert body["requires_human_review"] is True
        case_id = str(body["case_id"])

        detail = client.get(f"/api/emergency/{case_id}")
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["case"]["status"] == "pending_review"
        assert detail_body["recommendation"]["status"] == "pending_review"
        assert detail_body["sources"]
        assert detail_body["hospital_entries"]
        assert detail_body["routes"]
        assert {route["algorithm"] for route in detail_body["routes"]} == {
            "astar",
            "dijkstra",
        }
        event_types = [event["event_type"] for event in detail_body["audit_events"]]
        for required in (
            "case_received",
            "fields_extracted",
            "protocols_retrieved",
            "resources_filtered",
            "route_computed",
            "safety_validated",
            "recommendation_created",
        ):
            assert required in event_types
        assert [event["seq"] for event in detail_body["audit_events"]] == list(
            range(1, len(detail_body["audit_events"]) + 1)
        )

        approved = client.post(
            f"/api/reviews/{case_id}/approve",
            json={"reviewer": "op-demo", "notes": "Reviewed synthetic draft."},
        )
        assert approved.status_code == 200, approved.text
        assert approved.json()["status"] == "approved"
        final_detail = client.get(f"/api/emergency/{case_id}").json()
        assert final_detail["case"]["status"] == "approved"
        assert final_detail["audit_events"][-1]["event_type"] == "review_approved"


def test_default_app_recompute_and_operator_corrections_flow(
    tmp_path: Path,
) -> None:
    app = build_default_application(\n        _settings(tmp_path),\n        experiments_dir=tmp_path / "empty-experiments",\n    )
    with TestClient(app) as client:
        created = client.post(
            "/api/emergency/text",
            json={"text": "Mirpur 10 fever and headache, age 30."},
        )
        assert created.status_code == 201, created.text
        case_id = str(created.json()["case_id"])
        edited = client.put(
            f"/api/emergency/{case_id}/fields",
            json={
                "breathing": "difficult",
                "age_years": 31,
                "operator_id": "op-1",
            },
        )
        assert edited.status_code == 200, edited.text
        edited_body = edited.json()
        assert edited_body["patient_fields"]["breathing"] == "difficult"
        assert edited_body["patient_fields"]["age_years"] == 31
        assert edited_body["patient_fields"]["extraction_method"] == "operator"
        recomputed = client.post(
            "/api/recommendations",
            json={"case_id": case_id},
        )
        assert recomputed.status_code == 200, recomputed.text
        detail = client.get(f"/api/emergency/{case_id}").json()
        assert detail["sources"]
        assert detail["routes"]
        assert detail["case"]["status"] == "pending_review"

