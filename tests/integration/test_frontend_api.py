"""Integration tests: real HttpxTriageAPI client against the FastAPI backend."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from app.config import FrontendConfig
from app.utils.clients import APIError, HttpxTriageAPI
from fastapi.testclient import TestClient

from fakes import TestBackend
from triage.core.exceptions import ServiceUnavailableError


@contextmanager
def _api_for(backend: TestBackend) -> Iterator[HttpxTriageAPI]:
    with TestClient(backend.app, base_url="http://testserver") as test_client:
        yield HttpxTriageAPI(
            config=FrontendConfig(api_base_url="http://testserver"),
            client=test_client,
        )


def test_frontend_client_end_to_end_text_case_workflow(
    backend: TestBackend,
) -> None:
    with _api_for(backend) as api:
        health = api.health()
        assert health["status"] == "ok"
        assert health["db"] == "ok"
        assert api.list_ambulances()["ambulances"] == []
        assert api.list_hospitals()["hospitals"] == []

        submitted = api.post_text(
            "Synthetic emergency chest pain text",
            operator_id="op-1",
        )
        case_id = str(submitted["case_id"])
        assert submitted["status"] == "pending_review"
        assert submitted["input_type"] == "text"
        assert submitted["requires_human_review"] is True

        detail = api.get_case(case_id)
        assert detail["case"]["case_id"] == case_id
        assert detail["case"]["status"] == "pending_review"
        assert detail["recommendation"]["status"] == "pending_review"
        assert len(detail["audit_events"]) >= 1

        transcript_result = api.update_transcript(
            case_id,
            "Edited synthetic transcript",
            operator_id="op-1",
        )
        assert transcript_result["transcript_edited"] == ("Edited synthetic transcript")
        assert api.get_case(case_id)["case"]["transcript_edited"] == (
            "Edited synthetic transcript"
        )

        fields_result = api.update_fields(
            case_id,
            {"breathing": "normal", "age_years": 50},
            operator_id="op-1",
        )
        updated_fields = fields_result["patient_fields"]
        assert updated_fields["breathing"] == "normal"
        assert updated_fields["age_years"] == 50
        assert updated_fields["extraction_method"] == "operator"

        recomputed = api.post_recommendation(case_id)
        assert recomputed["status"] == "pending_review"

        approved = api.approve(
            case_id,
            "reviewer-1",
            "Reviewed synthetic draft",
        )
        assert approved["status"] == "approved"
        assert approved["review"]["decision"] == "approved"
        refreshed = api.get_case(case_id)
        assert refreshed["case"]["status"] == "approved"
        assert refreshed["review"]["reviewer"] == "reviewer-1"

        audit_response = api.audit_logs(
            case_id=case_id,
            event_type="review_approved",
            limit=10,
        )
        assert len(audit_response["events"]) == 1
        assert audit_response["events"][0]["actor"] == "operator:reviewer-1"

        with pytest.raises(APIError) as duplicate:
            api.approve(case_id, "reviewer-2")
        assert duplicate.value.status_code == 409
        assert duplicate.value.code == "conflict"
        assert duplicate.value.correlation_id

        with pytest.raises(APIError) as terminal_edit:
            api.update_fields(case_id, {"age_years": 51}, operator_id="op-2")
        assert terminal_edit.value.status_code == 409
        assert terminal_edit.value.code == "conflict"


def test_frontend_client_audio_upload_and_reject_workflow(
    backend: TestBackend,
) -> None:
    with _api_for(backend) as api:
        audio_result = api.post_audio(
            b"RIFF-synthetic-audio",
            "synthetic_clip.wav",
            operator_id="op-audio",
        )
        case_id = str(audio_result["case_id"])
        assert audio_result["input_type"] == "audio"
        assert audio_result["transcript"] == "Synthetic fake ASR transcript."
        assert audio_result["asr_metadata"]["model_name"] == "fake-asr"

        rejected = api.reject(case_id, "reviewer-2", "Synthetic rejection reason")
        assert rejected["status"] == "rejected"
        assert rejected["review"]["decision"] == "rejected"

        with pytest.raises(APIError) as duplicate:
            api.reject(case_id, "reviewer-3")
        assert duplicate.value.status_code == 409
        assert duplicate.value.code == "conflict"


def test_frontend_client_surfaces_validation_and_not_found_envelopes(
    backend: TestBackend,
) -> None:
    with _api_for(backend) as api:
        with pytest.raises(APIError) as validation:
            api.post_text("   ")
        assert validation.value.status_code == 422
        assert validation.value.code == "validation_error"
        assert validation.value.details
        assert validation.value.correlation_id

        with pytest.raises(APIError) as not_found:
            api.get_case("missing-case-id")
        assert not_found.value.status_code == 404
        assert not_found.value.code == "not_found"
        assert "missing-case-id" in not_found.value.message

        with pytest.raises(APIError) as unsupported_audio:
            api.post_audio(b"not-audio", "payload.txt")
        assert unsupported_audio.value.status_code == 415
        assert unsupported_audio.value.code == "unsupported_media_type"


def test_frontend_client_handles_orchestrator_unavailable_503(
    backend: TestBackend,
) -> None:
    backend.orchestrator.process_error = ServiceUnavailableError(
        "Orchestrator integration is not configured"
    )
    with _api_for(backend) as api:
        with pytest.raises(APIError) as unavailable:
            api.post_text("Synthetic emergency text", operator_id="op-1")
        error = unavailable.value
        assert error.status_code == 503
        assert error.code == "service_unavailable"
        assert error.message == "Orchestrator integration is not configured"
        assert error.correlation_id


def test_frontend_client_reads_measured_evaluation_artifact(
    backend: TestBackend,
    tmp_path: Path,
) -> None:
    with _api_for(backend) as api:
        empty_summary = api.evaluation_summary()
        assert empty_summary["status"] == "not_measured"
        assert empty_summary["metrics"] is None

        run_dir = tmp_path / "experiments" / "run-001"
        run_dir.mkdir(parents=True)
        artifact = {
            "status": "measured",
            "run_id": "run-001",
            "run_date": "2027-01-01",
            "config": "synthetic-dev",
            "sample_size": 4,
            "metrics": {"wer": 0.25, "safety_failures": 0},
        }
        (run_dir / "metrics.json").write_text(
            json.dumps(artifact),
            encoding="utf-8",
        )
        measured = api.evaluation_summary()
        assert measured["status"] == "measured"
        assert measured["run_id"] == "run-001"
        assert measured["metrics"]["wer"] == 0.25
        assert measured["metrics"]["safety_failures"] == 0
