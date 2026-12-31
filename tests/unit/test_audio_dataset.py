"""Tests for the synthetic audio fixture dataset and manifest validation."""

from __future__ import annotations

import importlib.util
import json
import sys
import wave
from pathlib import Path
from types import ModuleType

REPO_ROOT = Path(__file__).resolve().parents[2]
AUDIO_DIR = REPO_ROOT / "data" / "audio"
SCRIPT_PATH = REPO_ROOT / "scripts" / "generate_audio.py"


def _load_audio_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("m2_generate_audio_test", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["m2_generate_audio_test"] = module
    spec.loader.exec_module(module)
    return module


def test_repository_audio_manifest_validates() -> None:
    module = _load_audio_module()
    errors = module.validate_audio_dataset(AUDIO_DIR)
    assert errors == []
    records = [
        json.loads(line)
        for line in (AUDIO_DIR / "manifest.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    assert len(records) == 36
    assert {r["condition"] for r in records} == {"clean", "noisy"}
    assert {r["language"] for r in records} == {"bangla", "banglish", "english"}
    config = json.loads(
        (AUDIO_DIR / "generation_config.json").read_text(encoding="utf-8")
    )
    assert config["sample_rate"] == 16000
    assert config["channels"] == 1
    assert "deterministic_formant" == config["engine"]
    assert "not intelligible speech" in config["limitations"]


def test_audio_generation_produces_16khz_mono_wav_and_gold_transcripts(
    tmp_path: Path,
) -> None:
    module = _load_audio_module()
    records = module.generate_audio_dataset(
        out_dir=tmp_path / "audio",
        scenarios_dir=REPO_ROOT / "data" / "scenarios",
        count=6,
        seed=20261228,
    )
    assert len(records) == 6
    for record in records:
        assert record["synthetic"] is True
        assert record["sample_rate"] == 16000
        assert record["channels"] == 1
        assert record["gold_transcript"].strip()
        clip_path = tmp_path / "audio" / record["file"]
        assert clip_path.is_file()
        with wave.open(str(clip_path), "rb") as handle:
            assert handle.getframerate() == 16000
            assert handle.getnchannels() == 1
            assert handle.getsampwidth() == 2
            assert handle.getnframes() > 0
    assert {r["condition"] for r in records} == {"clean", "noisy"}


def test_audio_generation_is_deterministic(tmp_path: Path) -> None:
    module = _load_audio_module()
    first = module.generate_audio_dataset(
        out_dir=tmp_path / "first",
        scenarios_dir=REPO_ROOT / "data" / "scenarios",
        count=6,
        seed=20261228,
    )
    second = module.generate_audio_dataset(
        out_dir=tmp_path / "second",
        scenarios_dir=REPO_ROOT / "data" / "scenarios",
        count=6,
        seed=20261228,
    )
    assert first == second


def test_audio_validation_detects_missing_file_and_bad_manifest(tmp_path: Path) -> None:
    module = _load_audio_module()
    out = tmp_path / "broken"
    out.mkdir()
    (out / "manifest.jsonl").write_text("not json\n", encoding="utf-8")
    (out / "generation_config.json").write_text("{}", encoding="utf-8")
    errors = module.validate_audio_dataset(out)
    assert errors and "Invalid manifest" in errors[0]
