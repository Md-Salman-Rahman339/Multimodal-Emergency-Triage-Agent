"""Lazy, cached faster-whisper ASR adapter implementing the speech contract.

The real faster-whisper model is imported lazily so unit tests, CI and non-audio
workflows never download weights. Tests inject a model-shaped fake object.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from triage.core.exceptions import ServiceUnavailableError, TriageValidationError
from triage.core.models import TranscriptResult, TranscriptSegment
from triage.speech.audio import (
    DEFAULT_MAX_AUDIO_SECONDS,
    DEFAULT_MAX_UPLOAD_MB,
    AudioInput,
    load_audio_file,
)

_MODEL_CACHE: dict[tuple[str, str, str], Any] = {}


def clear_model_cache() -> None:
    """Clear the process-wide faster-whisper model cache (for tests)."""
    _MODEL_CACHE.clear()


class FasterWhisperAdapter:
    """faster-whisper adapter with lazy cached model loading and typed results."""

    def __init__(
        self,
        *,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        model: Any | None = None,
        beam_size: int = 5,
        max_upload_mb: int = DEFAULT_MAX_UPLOAD_MB,
        max_audio_seconds: int = DEFAULT_MAX_AUDIO_SECONDS,
        language: str | None = "bn",
    ) -> None:
        cleaned_size = model_size.strip()
        cleaned_device = device.strip()
        cleaned_compute = compute_type.strip()
        if not cleaned_size or not cleaned_device or not cleaned_compute:
            raise TriageValidationError(
                "model_size, device and compute_type must not be empty."
            )
        if beam_size < 1:
            raise TriageValidationError("beam_size must be >= 1.")
        self._model_size = cleaned_size
        self._device = cleaned_device
        self._compute_type = cleaned_compute
        self._model = model
        self._beam_size = beam_size
        self._max_upload_mb = max_upload_mb
        self._max_audio_seconds = max_audio_seconds
        self._language = language

    @property
    def model_name(self) -> str:
        """Configured model label reported in transcript metadata."""
        return f"faster-whisper:{self._model_size}"

    def _get_model(self) -> Any:
        if self._model is not None:
            return self._model
        cache_key = (self._model_size, self._device, self._compute_type)
        cached = _MODEL_CACHE.get(cache_key)
        if cached is not None:
            self._model = cached
            return cached
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise ServiceUnavailableError(
                "faster-whisper is not installed; install requirements to transcribe."
            ) from exc
        try:
            model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type,
            )
        except Exception as exc:
            raise ServiceUnavailableError(
                "faster-whisper model could not be loaded."
            ) from exc
        _MODEL_CACHE[cache_key] = model
        self._model = model
        return model

    def _resolve_audio(self, audio: AudioInput | str | Path) -> AudioInput:
        if isinstance(audio, AudioInput):
            return audio
        return load_audio_file(
            audio,
            max_mb=self._max_upload_mb,
            max_seconds=self._max_audio_seconds,
        )

    def _safe_probability(self, value: Any) -> float | None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        probability = float(value)
        if 0.0 <= probability <= 1.0:
            return probability
        return None

    def transcribe(
        self,
        audio: AudioInput | str | Path,
        *,
        language: str | None = "bn",
        vad_filter: bool = False,
    ) -> TranscriptResult:
        """Transcribe validated audio and return metadata plus typed failures."""
        started = time.perf_counter()
        audio_input = self._resolve_audio(audio)
        effective_language = self._language if language is None else language
        if effective_language is not None and not effective_language.strip():
            effective_language = None
        model = self._get_model()
        try:
            raw_segments, info = model.transcribe(
                audio_input.samples,
                language=effective_language,
                task="transcribe",
                vad_filter=vad_filter,
                beam_size=self._beam_size,
            )
            raw_list = list(raw_segments)
        except Exception:
            runtime_ms = (time.perf_counter() - started) * 1000.0
            return TranscriptResult(
                text="",
                language=effective_language,
                language_probability=None,
                duration_sec=audio_input.duration_sec,
                runtime_ms=runtime_ms,
                model_name=self.model_name,
                segments=[],
                status="error",
                error="transcription_failed",
            )

        segments: list[TranscriptSegment] = []
        for raw in raw_list:
            start = max(0.0, float(getattr(raw, "start", 0.0)))
            end = max(start, float(getattr(raw, "end", start)))
            segment_text = str(getattr(raw, "text", "")).strip()
            avg_raw = getattr(raw, "avg_logprob", None)
            avg_logprob = (
                float(avg_raw)
                if isinstance(avg_raw, (int, float)) and not isinstance(avg_raw, bool)
                else None
            )
            segments.append(
                TranscriptSegment(
                    start_sec=start,
                    end_sec=end,
                    text=segment_text,
                    avg_logprob=avg_logprob,
                )
            )
        text = " ".join(seg.text for seg in segments if seg.text).strip()
        detected_language = getattr(info, "language", None)
        if not isinstance(detected_language, str) or not detected_language.strip():
            detected_language = effective_language
        probability = self._safe_probability(
            getattr(info, "language_probability", None)
        )
        raw_duration = getattr(info, "duration", None)
        if (
            isinstance(raw_duration, (int, float))
            and not isinstance(raw_duration, bool)
            and float(raw_duration) > 0.0
        ):
            duration_sec = float(raw_duration)
        else:
            duration_sec = audio_input.duration_sec
        runtime_ms = (time.perf_counter() - started) * 1000.0
        return TranscriptResult(
            text=text,
            language=detected_language,
            language_probability=probability,
            duration_sec=duration_sec,
            runtime_ms=runtime_ms,
            model_name=self.model_name,
            segments=segments,
            status="ok" if text else "empty",
            error=None,
        )


__all__ = ["FasterWhisperAdapter", "clear_model_cache"]
