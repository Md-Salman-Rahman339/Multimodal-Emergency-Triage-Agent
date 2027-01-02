"""Offline integration tests connecting Member 2 modules to Member 3 contracts."""

from __future__ import annotations

import importlib.util
import io
import json
import sys
import wave
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import numpy as np

from fakes import FakeASRService, FakeLLMClient
from triage.agent import (
    ToolName,
    ToolRegistry,
    TriageOrchestrator,
    make_extract_fields_tool,
    make_transcribe_audio_tool,
)
from triage.core.enums import (
    AmbulanceStatus,
    CaseStatus,
    HospitalStatus,
    InputType,
    VehicleType,
)
from triage.core.models import (
    AmbulanceInfo,
    AmbulanceRecommendation,
    CaseRecord,
    ExcludedResource,
    HospitalCandidate,
    HospitalInfo,
    HospitalRecommendation,
    PatientFields,
    RouteResult,
)
from triage.nlp import HybridExtractor, RegexExtractor
from triage.rag import (
    FAISSRetriever,
    FAISSStore,
    HashFakeEmbedder,
    chunk_corpus,
    load_protocol_corpus,
)
from triage.speech import FasterWhisperAdapter

REPO_ROOT = Path(__file__).resolve().parents[2]
PROTOCOLS_DIR = REPO_ROOT / "data" / "protocols"
MANIFEST_PATH = REPO_ROOT / "data" / "audio" / "manifest.jsonl"
EVAL_SCRIPT = REPO_ROOT / "scripts" / "run_evaluation.py"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _build_retriever() -> FAISSRetriever:
    docs, _ = load_protocol_corpus(PROTOCOLS_DIR, include_drafts=True)
    chunks = chunk_corpus(docs, max_chars=700, overlap_chars=100)
    embedder = HashFakeEmbedder(dim=64)
    store = FAISSStore(dim=64)
    store.add(chunks, embedder.embed_passages([chunk.text for chunk in chunks]))
    return FAISSRetriever(embedder=embedder, store=store)


class _AmbulanceService:
    def recommend(self, origin_node_id: str) -> AmbulanceRecommendation:
        return AmbulanceRecommendation(
            selected_ambulance_id="amb-001",
            selected_route=RouteResult(
                found=True,
                path_node_ids=[origin_node_id, "mohakhali"],
                cost_min=5.0,
                distance_km=3.0,
                explored_nodes=2,
                runtime_ms=0.5,
            ),
            candidates=["amb-001"],
            excluded=[ExcludedResource(resource_id="amb-002", reason="status_busy")],
        )


class _HospitalService:
    def recommend(
        self, origin_node_id: str, required_facilities: frozenset[str]
    ) -> HospitalRecommendation:
        return HospitalRecommendation(
            required_facilities=sorted(required_facilities),
            ranked=[
                HospitalCandidate(
                    hospital_id="hosp-001",
                    name="Synthetic General Hospital",
                    rank=1,
                    estimated_cost_min=6.0,
                    route=RouteResult(
                        found=True,
                        path_node_ids=[origin_node_id, "mohakhali"],
                        cost_min=6.0,
                        distance_km=4.0,
                        explored_nodes=3,
                        runtime_ms=0.5,
                    ),
                    reasons=["open", "ed_active", "required_facilities_met"],
                )
            ],
            excluded=[ExcludedResource(resource_id="hosp-002", reason="no_capacity")],
        )


def _catalogs() -> tuple[dict[str, AmbulanceInfo], dict[str, HospitalInfo]]:
    ambulance = {
        "amb-001": AmbulanceInfo(
            ambulance_id="amb-001",
            call_sign="A-1",
            status=AmbulanceStatus.AVAILABLE,
            node_id="mirpur_10",
            vehicle_type=VehicleType.ADVANCED,
            crew_count=2,
            speed_kmph=40.0,
            equipment=["oxygen"],
            fuel_pct=90,
        )
    }
    hospital = {
        "hosp-001": HospitalInfo(
            hospital_id="hosp-001",
            name="Synthetic General Hospital",
            node_id="mohakhali",
            ed_active=True,
            capacity=12,
            ed_beds_free=5,
            status=HospitalStatus.OPEN,
            facilities={
                "er_basic": True,
                "cardiac_care": True,
                "ventilator": True,
                "trauma": True,
                "burn_unit": True,
                "pediatric": True,
                "imaging": True,
            },
        )
    }
    return ambulance, hospital


def _wav_bytes(duration_sec: float = 1.0) -> bytes:
    sample_rate = 16000
    t = np.arange(int(sample_rate * duration_sec), dtype=np.float64) / sample_rate
    samples = (0.4 * np.sin(2.0 * np.pi * 440.0 * t) * 32767.0).astype("<i2")
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(samples.tobytes())
    return buffer.getvalue()


def _text_case(text: str) -> CaseRecord:
    now = _now()
    return CaseRecord(
        case_id="m2-case-text",
        input_type=InputType.TEXT,
        status=CaseStatus.RECEIVED,
        raw_text=text,
        created_at=now,
        updated_at=now,
    )


def test_regex_extraction_flows_through_orchestrator_to_pending_review() -> None:
    amb_catalog, hosp_catalog = _catalogs()
    orchestrator = TriageOrchestrator(
        extractor=RegexExtractor(),
        retriever=_build_retriever(),
        ambulance_service=_AmbulanceService(),
        hospital_service=_HospitalService(),
        ambulance_catalog=amb_catalog,
        hospital_catalog=hosp_catalog,
    )
    case = _text_case("মিরপুর ১০ এ একজন ৬৫ বছরের মানুষের বুকে ব্যথা হচ্ছে।")
    result = orchestrator.process(case)
    assert result.status is CaseStatus.PENDING_REVIEW
    fields = result.draft.extracted_fields
    assert fields.location_node_id == "mirpur_10"
    assert fields.age_years == 65
    assert fields.reported_symptoms == ["chest_pain"]
    assert result.draft.requires_human_review is True
    assert result.draft.sources
    event_types = [event.event_type for event in result.audit_events]
    assert event_types == [
        "case_received",
        "fields_extracted",
        "protocols_retrieved",
        "resources_filtered",
        "route_computed",
        "resources_filtered",
        "safety_validated",
        "recommendation_created",
    ]
    assert result.safety.requires_review is True


def test_hybrid_extraction_flows_through_orchestrator() -> None:
    fake_llm = FakeLLMClient(
        {
            "location_text": "Mirpur 10",
            "location_node_id": None,
            "reported_symptoms": ["fever"],
            "age_years": 30,
            "consciousness": "unknown",
            "breathing": "unknown",
        }
    )
    amb_catalog, hosp_catalog = _catalogs()
    orchestrator = TriageOrchestrator(
        extractor=HybridExtractor(fake_llm),
        retriever=_build_retriever(),
        ambulance_service=_AmbulanceService(),
        hospital_service=_HospitalService(),
        ambulance_catalog=amb_catalog,
        hospital_catalog=hosp_catalog,
    )
    result = orchestrator.process(_text_case("Mirpur 10 fever, age 30"))
    fields = result.draft.extracted_fields
    assert fields.location_node_id == "mirpur_10"
    assert fields.reported_symptoms == ["fever"]
    assert fields.age_years == 30
    assert fields.extraction_method.value == "hybrid"
    assert result.status is CaseStatus.PENDING_REVIEW
    assert len(fake_llm.calls) == 1


def test_shared_fake_asr_audio_path_orders_asr_before_extraction() -> None:
    fake_asr = FakeASRService("মিরপুর ১০ এলাকায় জ্বর এবং মাথাব্যথা।", language="bn")
    amb_catalog, hosp_catalog = _catalogs()
    orchestrator = TriageOrchestrator(
        asr_adapter=fake_asr,
        extractor=RegexExtractor(),
        retriever=_build_retriever(),
        ambulance_service=_AmbulanceService(),
        hospital_service=_HospitalService(),
        ambulance_catalog=amb_catalog,
        hospital_catalog=hosp_catalog,
    )
    now = _now()
    case = CaseRecord(
        case_id="m2-case-audio",
        input_type=InputType.AUDIO,
        status=CaseStatus.RECEIVED,
        audio_ref="synthetic/sample.wav",
        created_at=now,
        updated_at=now,
    )
    result = orchestrator.process(case)
    assert fake_asr.calls[0]["audio_ref"] == "synthetic/sample.wav"
    assert result.draft.extracted_fields.location_node_id == "mirpur_10"
    assert result.draft.extracted_fields.reported_symptoms == ["fever", "headache"]
    event_types = [event.event_type for event in result.audit_events]
    assert event_types.index("asr_completed") < event_types.index("fields_extracted")
    assert result.status is CaseStatus.PENDING_REVIEW


def test_faster_whisper_adapter_with_audio_ref_path_through_orchestrator(
    tmp_path: Path,
) -> None:
    class _FakeWhisper:
        def transcribe(
            self, samples: np.ndarray, *, language: str | None, **kwargs: Any
        ) -> tuple[list[Any], Any]:
            del samples, language, kwargs
            return (
                [
                    SimpleNamespace(
                        start=0.0, end=1.0, text="Fever at Mirpur 10", avg_logprob=-0.1
                    )
                ],
                SimpleNamespace(language="en", language_probability=0.9, duration=1.0),
            )

    audio_path = tmp_path / "clip.wav"
    audio_path.write_bytes(_wav_bytes())
    adapter = FasterWhisperAdapter(model=_FakeWhisper(), model_size="tiny")
    amb_catalog, hosp_catalog = _catalogs()
    orchestrator = TriageOrchestrator(
        asr_adapter=adapter,
        extractor=RegexExtractor(),
        retriever=_build_retriever(),
        ambulance_service=_AmbulanceService(),
        hospital_service=_HospitalService(),
        ambulance_catalog=amb_catalog,
        hospital_catalog=hosp_catalog,
    )
    case = CaseRecord(
        case_id="m2-case-real-adapter",
        input_type=InputType.AUDIO,
        status=CaseStatus.RECEIVED,
        audio_ref=str(audio_path),
        created_at=_now(),
        updated_at=_now(),
    )
    result = orchestrator.process(case)
    assert result.status is CaseStatus.PENDING_REVIEW
    assert result.draft.extracted_fields.location_node_id == "mirpur_10"
    assert "fever" in result.draft.extracted_fields.reported_symptoms
    events = [event.event_type for event in result.audit_events]
    assert "asr_completed" in events


def test_member3_tool_registry_accepts_member2_extractor_and_asr_adapters() -> None:
    registry = ToolRegistry()
    registry.register(make_extract_fields_tool(RegexExtractor()))
    extract_result = registry.run(ToolName.EXTRACT_FIELDS, {"text": "Mirpur 10 fever"})
    assert extract_result.ok is True
    assert isinstance(extract_result.output, PatientFields)
    assert extract_result.output.location_node_id == "mirpur_10"
    assert extract_result.output.reported_symptoms == ["fever"]

    asr_registry = ToolRegistry()
    fake_asr = FakeASRService("Mirpur 10 fever")
    asr_registry.register(make_transcribe_audio_tool(fake_asr))
    asr_result = asr_registry.run(
        ToolName.TRANSCRIBE_AUDIO, {"audio_ref": "clip.wav", "language": "bn"}
    )
    assert asr_result.ok is True
    assert asr_result.output.text == "Mirpur 10 fever"
    assert asr_result.output.language == "bn"


def _load_eval_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("m2_run_eval_test", EVAL_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["m2_run_eval_test"] = module
    spec.loader.exec_module(module)
    return module


def test_offline_evaluation_script_reports_measured_split_metrics() -> None:
    module = _load_eval_script()
    report = module.evaluate_extraction_split("dev")
    assert report["config"]["split"] == "dev"
    assert report["config"]["n"] == 138
    metrics = report["metrics"]
    assert metrics["n"] == 138
    assert 0.0 <= metrics["exact_match_accuracy"] <= 1.0
    assert 0.0 <= metrics["fabricated_values"]["rate"] <= 1.0
    assert metrics["missing_fields"]["field_accuracy"] >= 0.0
    # Re-running produces identical metrics (deterministic, no random seeds).
    assert module.evaluate_extraction_split("dev")["metrics"] == metrics


def test_offline_wer_evaluation_on_audio_manifest_uses_gold_transcripts() -> None:
    module = _load_eval_script()
    manifest = [
        json.loads(line)
        for line in MANIFEST_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    hypotheses = {str(rec["audio_id"]): str(rec["gold_transcript"]) for rec in manifest}
    report = module.evaluate_wer_hypotheses(MANIFEST_PATH, hypotheses)
    assert report["config"]["n"] == 36
    assert report["metrics"]["overall"]["corpus_wer"] == 0.0
    assert set(report["metrics"]["by_language"]) == {"bangla", "banglish", "english"}
    assert set(report["metrics"]["by_condition"]) == {"clean", "noisy"}
