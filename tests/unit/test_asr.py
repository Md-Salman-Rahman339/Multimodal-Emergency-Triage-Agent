"""Offline tests for audio preprocessing and the faster-whisper adapter."""

from __future__ import annotations

import io
import sys
import types
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from triage.core.exceptions import (
    PayloadTooLargeError,
    ServiceUnavailableError,
    TriageValidationError,
    UnsupportedMediaTypeError,
)
from triage.speech import (
    AudioInput,
    FasterWhisperAdapter,
    TARGET_SAMPLE_RATE,
    clear_model_cache,
    load_audio_file,
    preprocess_audio,
)


def _sine(
    duration_sec: float, sample_rate: int = TARGET_SAMPLE_RATE, freq: float = 440.0
) -> np.ndarray:
    t = np.arange(int(round(duration_sec * sample_rate)), dtype=np.float64) / sample_rate
    return (0.5 * np.sin(2.0 * np.pi * freq * t)).astype(np.float32)


def _wav_bytes(
    samples: np.ndarray,
    *,
    sample_rate: int = TARGET_SAMPLE_RATE,
    channels: int = 1,
    sample_width: int = 2,
) -> bytes:
    array = np.asarray(samples, dtype=np.float32)
    if array.ndim == 1 and channels == 2:
        array = np.column_stack([array, array * 0.5])
    flat = array.reshape(-1)
    if sample_width == 2:
        pcm = (np.clip(flat, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
    else:
        pcm = (np.clip(flat, -1.0, 1.0) * 127.0 + 128.0).astype(np.uint8).tobytes()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(sample_width)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm)
    return buffer.getvalue()


@dataclass
class _FakeSegment:
    start: float
    end: float
    text: str
    avg_logprob: float | None = -0.2


@dataclass
class _FakeInfo:
    language: str = "bn"
    language_probability: float = 0.91
    duration: float = 2.0


class _FakeWhisperModel:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def transcribe(
        self,
        samples: np.ndarray,
        *,
        language: str | None,
        task: str,
        vad_filter: bool,
        beam_size: int,
    ) -> tuple[list[_FakeSegment], _FakeInfo]:
        self.calls.append(
            {
                "samples_shape": samples.shape,
                "samples_dtype": str(samples.dtype),
                "language": language,
                "task": task,
                "vad_filter": vad_filter,
                "beam_size": beam_size,
            }
        )
        return (
            [
                _FakeSegment(0.0, 1.0, "মিরপুর ১০"),
                _FakeSegment(1.0, 2.0, "বুকে ব্যথা"),
            ],
            _FakeInfo(),
        )


def test_preprocess_mono_16khz_wav_returns_audio_input() -> None:
    data = _wav_bytes(_sine(1.0))
    audio = preprocess_audio(data, "sample.wav")
    assert isinstance(audio, AudioInput)
    assert audio.sample_rate == TARGET_SAMPLE_RATE
    assert audio.samples.dtype == np.float32
    assert audio.samples.ndim == 1
    assert audio.samples.shape == (16000,)
    assert audio.duration_sec == pytest.approx(1.0, abs=1e-3)
    assert float(np.max(np.abs(audio.samples))) <= 1.0


def test_preprocess_stereo_8khz_is_mixed_to_mono_and_resampled() -> None:
    data = _wav_bytes(_sine(1.0, sample_rate=8000), sample_rate=8000, channels=2)
    audio = preprocess_audio(data, "stereo.wav")
    assert audio.sample_rate == TARGET_SAMPLE_RATE
    assert audio.samples.ndim == 1
    assert audio.samples.shape == (16000,)
    assert audio.duration_sec == pytest.approx(1.0, abs=1e-3)


def test_preprocess_supports_8bit_wav() -> None:
    data = _wav_bytes(_sine(1.0), sample_width=1)
    audio = preprocess_audio(data, "eight.wav")
    assert audio.samples.shape == (16000,)
    assert np.all(np.isfinite(audio.samples))


def test_preprocess_rejects_empty_wrong_type_size_duration_and_bad_wav() -> None:
    with pytest.raises(TriageValidationError):
        preprocess_audio(b"", "a.wav")
    with pytest.raises(UnsupportedMediaTypeError):
        preprocess_audio(_wav_bytes(_sine(1.0)), "audio.txt")
    with pytest.raises(PayloadTooLargeError):
        preprocess_audio(b"x" * (1024 * 1024 + 1), "large.wav", max_mb=1)
    with pytest.raises(TriageValidationError):
        preprocess_audio(_wav_bytes(_sine(0.2)), "short.wav")
    with pytest.raises(TriageValidationError):
        preprocess_audio(_wav_bytes(_sine(2.0)), "long.wav", max_seconds=1)
    with pytest.raises(TriageValidationError):
        preprocess_audio(b"not a wav file", "corrupt.wav")
    with pytest.raises(UnsupportedMediaTypeError):
        preprocess_audio(_wav_bytes(_sine(1.0)), "no_extension")


def test_audio_input_contract_validation() -> None:
    samples = np.zeros(16000, dtype=np.float32)
    audio = AudioInput(samples=samples)
    assert audio.duration_sec == pytest.approx(1.0)
    with pytest.raises(ValueError):
        AudioInput(samples=samples, sample_rate=8000)
    with pytest.raises(ValueError):
        AudioInput(samples=np.zeros((16000, 2), dtype=np.float32))
    with pytest.raises(ValueError):
        AudioInput(samples=samples.astype(np.float64))
    bad = samples.copy()
    bad[0] = np.nan
    with pytest.raises(ValueError):
        AudioInput(samples=bad)


def test_load_audio_file_roundtrip_and_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "clip.wav"
    path.write_bytes(_wav_bytes(_sine(1.0)))
    audio = load_audio_file(path)
    assert audio.samples.shape == (16000,)
    with pytest.raises(TriageValidationError):
        load_audio_file(tmp_path / "missing.wav")


def test_faster_whisper_adapter_transcribes_with_injected_fake_model() -> None:
    fake = _FakeWhisperModel()
    adapter = FasterWhisperAdapter(model=fake, model_size="small", beam_size=5)
    audio = preprocess_audio(_wav_bytes(_sine(1.0)), "sample.wav")
    result = adapter.transcribe(audio, language="bn", vad_filter=True)
    assert result.status == "ok"
    assert result.text == "মিরপুর ১০ বুকে ব্যথা"
    assert result.language == "bn"
    assert result.language_probability == pytest.approx(0.91)
    assert result.duration_sec == pytest.approx(2.0)
    assert result.runtime_ms >= 0.0
    assert result.model_name == "faster-whisper:small"
    assert len(result.segments) == 2
    assert result.segments[0].start_sec == 0.0
    assert result.segments[1].end_sec == 2.0
    assert result.segments[0].avg_logprob == pytest.approx(-0.2)
    assert result.error is None
    assert fake.calls[0]["samples_shape"] == (16000,)
    assert fake.calls[0]["samples_dtype"] == "float32"
    assert fake.calls[0]["language"] == "bn"
    assert fake.calls[0]["task"] == "transcribe"
    assert fake.calls[0]["vad_filter"] is True
    assert fake.calls[0]["beam_size"] == 5


def test_faster_whisper_adapter_accepts_audio_ref_path(tmp_path: Path) -> None:
    path = tmp_path / "clip.wav"
    path.write_bytes(_wav_bytes(_sine(1.0)))
    fake = _FakeWhisperModel()
    adapter = FasterWhisperAdapter(model=fake)
    result = adapter.transcribe(str(path), language="bn")
    assert result.status == "ok"
    assert result.text


def test_faster_whisper_adapter_empty_and_error_results() -> None:
    class _EmptyModel:
        def transcribe(self, *args: Any, **kwargs: Any) -> tuple[list[Any], _FakeInfo]:
            return [], _FakeInfo(language="bn", language_probability=0.5, duration=1.0)

    class _BrokenModel:
        def transcribe(self, *args: Any, **kwargs: Any) -> Any:
            raise RuntimeError("model failure")

    audio = AudioInput(samples=np.zeros(16000, dtype=np.float32))
    empty = FasterWhisperAdapter(model=_EmptyModel()).transcribe(audio, language="bn")
    assert empty.status == "empty"
    assert empty.text == ""
    assert empty.segments == []
    assert empty.error is None
    broken = FasterWhisperAdapter(model=_BrokenModel()).transcribe(
        audio, language="bn"
    )
    assert broken.status == "error"
    assert broken.text == ""
    assert broken.error == "transcription_failed"
    assert broken.model_name == "faster-whisper:small"


def test_faster_whisper_adapter_model_cache_and_lazy_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[dict[str, Any]] = []

    class _CachedFakeWhisperModel:
        def __init__(
            self, model_size: str, *, device: str, compute_type: str
        ) -> None:
            created.append(
                {
                    "model_size": model_size,
                    "device": device,
                    "compute_type": compute_type,
                }
            )

        def transcribe(
            self, *args: Any, **kwargs: Any
        ) -> tuple[list[_FakeSegment], _FakeInfo]:
            return [_FakeSegment(0.0, 1.0, "ok")], _FakeInfo()

    module = types.ModuleType("faster_whisper")
    module.WhisperModel = _CachedFakeWhisperModel  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "faster_whisper", module)
    clear_model_cache()
    audio = AudioInput(samples=np.zeros(16000, dtype=np.float32))
    first = FasterWhisperAdapter(model_size="base", device="cpu", compute_type="int8")
    assert first._model is None  # lazy: no model until first use
    assert first.transcribe(audio, language="bn").status == "ok"
    second = FasterWhisperAdapter(model_size="base", device="cpu", compute_type="int8")
    assert second.transcribe(audio, language="bn").status == "ok"
    assert len(created) == 1
    assert created[0] == {
        "model_size": "base",
        "device": "cpu",
        "compute_type": "int8",
    }
    clear_model_cache()
    third = FasterWhisperAdapter(model_size="base", device="cpu", compute_type="int8")
    assert third.transcribe(audio, language="bn").status == "ok"
    assert len(created) == 2


def test_faster_whisper_adapter_missing_package_is_typed_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    clear_model_cache()
    adapter = FasterWhisperAdapter(model_size="tiny")
    audio = AudioInput(samples=np.zeros(16000, dtype=np.float32))
    with pytest.raises(ServiceUnavailableError):
        adapter.transcribe(audio, language="bn")
