"""Speech recognition interfaces, audio preprocessing and ASR adapters."""

from __future__ import annotations

from triage.speech.audio import (
    ALLOWED_AUDIO_CONTENT_TYPES,
    ALLOWED_AUDIO_SUFFIXES,
    DEFAULT_MAX_AUDIO_SECONDS,
    DEFAULT_MAX_UPLOAD_MB,
    MIN_AUDIO_SECONDS,
    TARGET_SAMPLE_RATE,
    AudioInput,
    load_audio_file,
    preprocess_audio,
)

__all__ = [
    "ALLOWED_AUDIO_CONTENT_TYPES",
    "ALLOWED_AUDIO_SUFFIXES",
    "DEFAULT_MAX_AUDIO_SECONDS",
    "DEFAULT_MAX_UPLOAD_MB",
    "MIN_AUDIO_SECONDS",
    "TARGET_SAMPLE_RATE",
    "AudioInput",
    "load_audio_file",
    "preprocess_audio",
]
