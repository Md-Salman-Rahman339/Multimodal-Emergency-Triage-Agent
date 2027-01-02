"""Audio validation, decoding, preprocessing and ``AudioInput`` contract.

Supports 8/16/24/32-bit PCM WAV decoding with the standard library. Other
allowlisted formats require the optional ``soundfile`` decoder; if it is not
installed a typed ``ServiceUnavailableError`` is raised rather than silently
failing. Processed audio is mono float32 at 16 kHz.
"""

from __future__ import annotations

import io
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from triage.core.exceptions import (
    PayloadTooLargeError,
    ServiceUnavailableError,
    TriageValidationError,
    UnsupportedMediaTypeError,
)

TARGET_SAMPLE_RATE = 16000
MIN_AUDIO_SECONDS = 0.5
DEFAULT_MAX_UPLOAD_MB = 25
DEFAULT_MAX_AUDIO_SECONDS = 120
ALLOWED_AUDIO_SUFFIXES: frozenset[str] = frozenset({".wav", ".mp3", ".m4a", ".ogg"})
ALLOWED_AUDIO_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/mpeg",
        "audio/mp3",
        "audio/mp4",
        "audio/x-m4a",
        "audio/m4a",
        "audio/ogg",
        "application/ogg",
    }
)


@dataclass(frozen=True)
class AudioInput:
    """Validated mono float32 audio waveform at 16 kHz.

    Attributes:
        samples: One-dimensional finite float32 waveform in ``[-1.0, 1.0]``.
        sample_rate: Always 16000 for processed audio.
        duration_sec: Duration in seconds derived from sample count and rate.
    """

    samples: NDArray[np.float32]
    sample_rate: int = TARGET_SAMPLE_RATE
    duration_sec: float = 0.0

    def __post_init__(self) -> None:
        if self.sample_rate != TARGET_SAMPLE_RATE:
            raise ValueError(
                f"AudioInput sample_rate must be {TARGET_SAMPLE_RATE}, "
                f"got {self.sample_rate}"
            )
        if self.samples.ndim != 1:
            raise ValueError("AudioInput samples must be a one-dimensional array")
        if self.samples.dtype != np.float32:
            raise ValueError("AudioInput samples must have dtype float32")
        if not bool(np.all(np.isfinite(self.samples))):
            raise ValueError("AudioInput samples must contain finite values only")
        expected_duration = float(self.samples.shape[0]) / float(self.sample_rate)
        if abs(self.duration_sec - expected_duration) > 1e-6:
            object.__setattr__(self, "duration_sec", expected_duration)


def _validate_upload(
    data: bytes, filename: str, *, max_mb: int, max_seconds: int
) -> str:
    if max_mb < 1:
        raise TriageValidationError("max_mb must be >= 1")
    if max_seconds < 1:
        raise TriageValidationError("max_seconds must be >= 1")
    if not isinstance(data, (bytes, bytearray)):
        raise TriageValidationError("Audio data must be bytes.")
    if len(data) == 0:
        raise TriageValidationError("Audio file must not be empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise PayloadTooLargeError(f"Audio upload exceeds {max_mb} MB limit.")
    suffix = Path(filename or "").suffix.lower()
    if suffix not in ALLOWED_AUDIO_SUFFIXES:
        raise UnsupportedMediaTypeError(
            "Only WAV, MP3, M4A or OGG audio uploads are supported."
        )
    return suffix


def _decode_wav(
    data: bytes,
) -> tuple[NDArray[np.float32], int, int]:
    """Decode PCM WAV bytes into ``(samples[frames, channels], rate, channels)``."""
    try:
        with wave.open(io.BytesIO(data), "rb") as handle:
            channels = handle.getnchannels()
            sample_width = handle.getsampwidth()
            sample_rate = handle.getframerate()
            frame_count = handle.getnframes()
            if channels not in {1, 2}:
                raise TriageValidationError(
                    f"Unsupported WAV channel count {channels}; only mono/stereo."
                )
            if sample_width not in {1, 2, 3, 4}:
                raise TriageValidationError(
                    f"Unsupported WAV sample width {sample_width * 8}-bit."
                )
            if sample_rate <= 0 or frame_count <= 0:
                raise TriageValidationError("WAV file contains no audio frames.")
            raw = handle.readframes(frame_count)
    except wave.Error as exc:
        raise TriageValidationError("Invalid WAV audio file.") from exc
    except EOFError as exc:
        raise TriageValidationError("Truncated WAV audio file.") from exc

    if sample_width == 1:
        unsigned8 = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
        floats = (unsigned8 - 128.0) / 128.0
    elif sample_width == 2:
        ints16 = np.frombuffer(raw, dtype="<i2").astype(np.float32)
        floats = ints16 / 32768.0
    elif sample_width == 3:
        unsigned24 = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        ints24 = unsigned24[:, 0] | (unsigned24[:, 1] << 8) | (unsigned24[:, 2] << 16)
        signed24 = np.where(ints24 >= 0x800000, ints24 - 0x1000000, ints24).astype(
            np.float32
        )
        floats = signed24 / 8388608.0
    else:
        ints32 = np.frombuffer(raw, dtype="<i4").astype(np.float32)
        floats = ints32 / 2147483648.0
    expected = frame_count * channels
    if floats.size < expected:
        raise TriageValidationError("WAV audio frames were truncated.")
    frames = floats[:expected].reshape(frame_count, channels)
    return np.ascontiguousarray(frames, dtype=np.float32), sample_rate, channels


def _decode_with_soundfile(
    data: bytes, suffix: str
) -> tuple[NDArray[np.float32], int, int]:
    try:
        import soundfile
    except ImportError as exc:
        raise ServiceUnavailableError(
            f"Decoding {suffix} requires the optional 'soundfile' decoder; "
            "convert audio to WAV or install soundfile."
        ) from exc
    try:
        decoded, sample_rate = soundfile.read(io.BytesIO(data), dtype="float32")
    except Exception as exc:
        raise TriageValidationError(f"Could not decode {suffix} audio.") from exc
    array = np.asarray(decoded, dtype=np.float32)
    if array.ndim == 1:
        array = array.reshape(-1, 1)
    if array.ndim != 2 or array.shape[0] == 0 or array.shape[1] not in {1, 2}:
        raise TriageValidationError("Decoded audio has an unsupported shape.")
    if sample_rate <= 0:
        raise TriageValidationError("Decoded audio has an invalid sample rate.")
    return (
        np.ascontiguousarray(array, dtype=np.float32),
        int(sample_rate),
        int(array.shape[1]),
    )


def _decode_audio(data: bytes, suffix: str) -> tuple[NDArray[np.float32], int, int]:
    if suffix == ".wav":
        return _decode_wav(data)
    return _decode_with_soundfile(data, suffix)


def _to_mono(frames: NDArray[np.float32]) -> NDArray[np.float32]:
    if frames.ndim != 2:
        raise TriageValidationError("Decoded audio must be a 2D frames array.")
    if frames.shape[1] == 1:
        return np.ascontiguousarray(frames[:, 0], dtype=np.float32)
    mixed = np.mean(frames, axis=1)
    return np.ascontiguousarray(mixed, dtype=np.float32)


def _resample_to_target(
    samples: NDArray[np.float32],
    source_rate: int,
    target_rate: int = TARGET_SAMPLE_RATE,
) -> NDArray[np.float32]:
    if source_rate <= 0:
        raise TriageValidationError("Source sample rate must be positive.")
    if source_rate == target_rate:
        return np.ascontiguousarray(samples, dtype=np.float32)
    if samples.shape[0] == 0:
        return np.zeros(0, dtype=np.float32)
    if samples.shape[0] == 1:
        target_len = max(1, int(round(target_rate / float(source_rate))))
        return np.full(target_len, samples[0], dtype=np.float32)
    duration_sec = samples.shape[0] / float(source_rate)
    target_length = max(1, int(round(duration_sec * target_rate)))
    old_positions = np.arange(samples.shape[0], dtype=np.float64) / float(source_rate)
    new_positions = np.arange(target_length, dtype=np.float64) / float(target_rate)
    resampled = np.interp(new_positions, old_positions, samples.astype(np.float64))
    return np.ascontiguousarray(resampled, dtype=np.float32)


def preprocess_audio(
    data: bytes,
    filename: str,
    *,
    max_mb: int = DEFAULT_MAX_UPLOAD_MB,
    max_seconds: int = DEFAULT_MAX_AUDIO_SECONDS,
) -> AudioInput:
    """Validate, decode, mono-mix, resample to 16 kHz and return ``AudioInput``."""
    suffix = _validate_upload(data, filename, max_mb=max_mb, max_seconds=max_seconds)
    frames, sample_rate, _channels = _decode_audio(data, suffix)
    mono = _to_mono(frames)
    resampled = _resample_to_target(mono, sample_rate, TARGET_SAMPLE_RATE)
    if resampled.size == 0:
        raise TriageValidationError("Audio contains no samples.")
    if not bool(np.all(np.isfinite(resampled))):
        raise TriageValidationError("Audio contains non-finite samples.")
    duration_sec = resampled.shape[0] / float(TARGET_SAMPLE_RATE)
    if duration_sec < MIN_AUDIO_SECONDS:
        raise TriageValidationError(
            f"Audio is too short ({duration_sec:.2f}s); minimum is "
            f"{MIN_AUDIO_SECONDS:.1f}s."
        )
    if duration_sec > float(max_seconds):
        raise TriageValidationError(
            f"Audio duration {duration_sec:.2f}s exceeds {max_seconds}s limit."
        )
    clipped = np.clip(resampled, -1.0, 1.0).astype(np.float32)
    return AudioInput(
        samples=np.ascontiguousarray(clipped, dtype=np.float32),
        sample_rate=TARGET_SAMPLE_RATE,
        duration_sec=duration_sec,
    )


def load_audio_file(
    path: str | Path,
    *,
    max_mb: int = DEFAULT_MAX_UPLOAD_MB,
    max_seconds: int = DEFAULT_MAX_AUDIO_SECONDS,
) -> AudioInput:
    """Read an audio file from disk and preprocess it with typed validation."""
    audio_path = Path(path)
    if not audio_path.is_file():
        raise TriageValidationError(f"Audio file not found: {audio_path.name}")
    if audio_path.stat().st_size > max_mb * 1024 * 1024:
        raise PayloadTooLargeError(f"Audio upload exceeds {max_mb} MB limit.")
    return preprocess_audio(
        audio_path.read_bytes(),
        audio_path.name,
        max_mb=max_mb,
        max_seconds=max_seconds,
    )


__all__ = [
    "ALLOWED_AUDIO_CONTENT_TYPES",
    "ALLOWED_AUDIO_SUFFIXES",
    "DEFAULT_MAX_AUDIO_SECONDS",
    "DEFAULT_MAX_UPLOAD_MB",
    "MIN_AUDIO_SECONDS",
    "TARGET_SAMPLE_RATE",
    "AudioInput",
    "_decode_audio",
    "_decode_wav",
    "_resample_to_target",
    "_to_mono",
    "_validate_upload",
    "load_audio_file",
    "preprocess_audio",
]
