"""Speech input contracts shared by audio preprocessing and ASR adapters.

The canonical ``AudioInput`` contract is a mono 16 kHz float32 waveform. The
implementation of decoding, validation and resampling lives in this module and is
extended by the Member 2 speech implementation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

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


__all__ = [
    "ALLOWED_AUDIO_CONTENT_TYPES",
    "ALLOWED_AUDIO_SUFFIXES",
    "DEFAULT_MAX_AUDIO_SECONDS",
    "DEFAULT_MAX_UPLOAD_MB",
    "MIN_AUDIO_SECONDS",
    "TARGET_SAMPLE_RATE",
    "AudioInput",
]
