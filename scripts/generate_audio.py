"""Deterministic synthetic audio fixture generator for Member 2 ASR testing.

The generator produces 16 kHz mono PCM WAV fixtures with gold transcripts from the
synthetic text scenarios. No real patient recordings are used. Because no offline
Bangla TTS engine is assumed in the project environment, the default engine is a
deterministic speech-like harmonic/formant synthesizer (``deterministic_formant``)
rather than an intelligible TTS voice; the manifest and README document this
limitation explicitly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = REPO_ROOT / "data" / "audio"
DEFAULT_SCENARIOS_DIR = REPO_ROOT / "data" / "scenarios"
DEFAULT_COUNT = 36
DEFAULT_SEED = 20261228
SAMPLE_RATE = 16000
CHANNELS = 1
ENGINE = "deterministic_formant"
ENGINE_VERSION = "1.0"


def _synthesize_waveform(text: str, *, seed: int, condition: str) -> np.ndarray:
    """Create a deterministic speech-like waveform from transcript text."""
    # Deterministic duration: 0.09 s per character, clamped to [1.0, 4.5] seconds.
    duration_sec = min(4.5, max(1.0, len(text) * 0.09))
    n_samples = int(SAMPLE_RATE * duration_sec)
    t = np.arange(n_samples, dtype=np.float64) / float(SAMPLE_RATE)

    # A short sequence of syllable-like tone bursts derived from text hash.
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    base_freq = 110.0 + (digest[0] / 255.0) * 120.0
    syllable_len = 0.16
    signal = np.zeros(n_samples, dtype=np.float64)
    pos = 0
    syllable = 0
    while pos < n_samples:
        length = max(1, int(sample_len := syllable_len * SAMPLE_RATE))
        end = min(n_samples, pos + length)
        local_t = t[pos:end]
        byte = digest[syllable % len(digest)]
        freq = base_freq * (0.75 + (byte / 255.0) * 0.9)
        envelope = np.sin(
            np.minimum(local_t - t[pos], (end - pos) / SAMPLE_RATE - (local_t - t[pos]))
            / sample_len
            * math.pi
        )
        envelope = np.maximum(envelope, 0.0)
        tone = (
            0.55 * np.sin(2.0 * math.pi * freq * local_t)
            + 0.25 * np.sin(2.0 * math.pi * (2.0 * freq) * local_t)
            + 0.20 * np.sin(2.0 * math.pi * (3.0 * freq) * local_t)
        )
        signal[pos:end] += 0.35 * envelope * tone
        pos = end
        syllable += 1

    if condition == "noisy":
        noise_rng = np.random.default_rng(seed)
        signal = signal + noise_rng.normal(0.0, 0.035, size=n_samples)

    peak = float(np.max(np.abs(signal))) if n_samples else 0.0
    if peak > 0.98:
        signal = signal * (0.98 / peak)
    return np.asarray(signal, dtype=np.float32)


def _write_wav(
    path: Path, samples: np.ndarray, *, sample_rate: int = SAMPLE_RATE
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(CHANNELS)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())


def _load_dev_scenarios(scenarios_dir: Path) -> list[dict[str, Any]]:
    path = scenarios_dir / "text" / "dev.jsonl"
    if not path.is_file():
        raise FileNotFoundError(f"Scenario dev split not found: {path}")
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _select_scenarios(
    scenarios: Sequence[dict[str, Any]], count: int
) -> list[dict[str, Any]]:
    by_language: dict[str, list[dict[str, Any]]] = {}
    for record in scenarios:
        by_language.setdefault(str(record["language_variant"]), []).append(record)
    languages = sorted(by_language)
    per_language = max(1, count // max(1, len(languages)))
    selected: list[dict[str, Any]] = []
    for language in languages:
        pool = by_language[language]
        selected.extend(pool[:per_language])
    index = 0
    while len(selected) < count:
        record = scenarios[index % len(scenarios)]
        if record not in selected:
            selected.append(record)
        index += 1
        if index > len(scenarios) * 4:
            break
    return selected[:count]


def generate_audio_dataset(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    scenarios_dir: Path = DEFAULT_SCENARIOS_DIR,
    count: int = DEFAULT_COUNT,
    seed: int = DEFAULT_SEED,
) -> list[dict[str, Any]]:
    """Generate WAV fixtures, manifest.jsonl and generation_config.json."""
    if count < 1:
        raise ValueError("count must be >= 1")
    out_dir.mkdir(parents=True, exist_ok=True)
    clips_dir = out_dir / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    scenarios = _load_dev_scenarios(scenarios_dir)
    selected = _select_scenarios(scenarios, count)
    manifest_records: list[dict[str, Any]] = []
    for idx, scenario in enumerate(selected, start=1):
        condition = "clean" if idx % 2 == 1 else "noisy"
        clip_seed = seed + idx
        text = str(scenario["text"])
        samples = _synthesize_waveform(text, seed=clip_seed, condition=condition)
        audio_id = f"aud-{idx:04d}"
        relative_file = f"clips/{audio_id}.wav"
        clip_path = out_dir / relative_file
        _write_wav(clip_path, samples)
        checksum = "sha256:" + hashlib.sha256(clip_path.read_bytes()).hexdigest()
        manifest_records.append(
            {
                "audio_id": audio_id,
                "file": relative_file,
                "source_scenario_id": scenario["scenario_id"],
                "gold_transcript": text,
                "language": scenario["language_variant"],
                "language_variant": scenario["language_variant"],
                "condition": condition,
                "duration_sec": round(len(samples) / SAMPLE_RATE, 4),
                "sample_rate": SAMPLE_RATE,
                "channels": CHANNELS,
                "format": "wav/pcm_s16le",
                "engine": ENGINE,
                "engine_version": ENGINE_VERSION,
                "voice": "synthetic_formant",
                "parameters": {
                    "generator_seed": seed,
                    "clip_seed": clip_seed,
                    "base_frequency_hz": "derived from text hash",
                    "noise_sigma": 0.035 if condition == "noisy" else 0.0,
                },
                "synthetic": True,
                "checksum": checksum,
            }
        )
    manifest_path = out_dir / "manifest.jsonl"
    manifest_path.write_text(
        "\n".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True)
            for record in manifest_records
        )
        + "\n",
        encoding="utf-8",
    )
    config: dict[str, Any] = {
        "seed": seed,
        "count": len(manifest_records),
        "engine": ENGINE,
        "engine_version": ENGINE_VERSION,
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
        "format": "wav/pcm_s16le",
        "conditions": ["clean", "noisy"],
        "scenario_split": "dev",
        "selection": "round-robin by language, first records per language",
        "audio_files_gitignored": True,
        "limitations": (
            "No offline Bangla TTS engine is assumed. Clips are deterministic "
            "speech-like formant waveforms for pipeline/format testing, not "
            "intelligible speech; WER on them does not measure real ASR accuracy."
        ),
    }
    (out_dir / "generation_config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest_records


def validate_audio_dataset(
    out_dir: Path = DEFAULT_OUT_DIR,
    *,
    expected_count: int | None = None,
    check_files: bool = True,
) -> list[str]:
    """Validate manifest.jsonl and generation_config.json; return error messages."""
    errors: list[str] = []
    manifest_path = out_dir / "manifest.jsonl"
    config_path = out_dir / "generation_config.json"
    if not manifest_path.is_file():
        return [f"Missing audio manifest: {manifest_path}"]
    if not config_path.is_file():
        errors.append(f"Missing audio generation config: {config_path}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        config = {}
        errors.append(f"Invalid generation_config.json: {exc}")
    try:
        records = [
            json.loads(line)
            for line in manifest_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    except (OSError, json.JSONDecodeError) as exc:
        return errors + [f"Invalid manifest.jsonl: {exc}"]
    if expected_count is not None and len(records) != expected_count:
        errors.append(f"Expected {expected_count} clips, found {len(records)}")
    if not 30 <= len(records) <= 50:
        errors.append(f"Audio dataset size {len(records)} outside 30-50")
    required = {
        "audio_id",
        "file",
        "gold_transcript",
        "language",
        "condition",
        "duration_sec",
        "sample_rate",
        "channels",
        "engine",
        "engine_version",
        "voice",
        "parameters",
        "synthetic",
        "checksum",
    }
    seen_ids: set[str] = set()
    languages: set[str] = set()
    conditions: set[str] = set()
    for index, record in enumerate(records, start=1):
        location = f"manifest.jsonl line {index}"
        missing = sorted(required - set(record))
        if missing:
            errors.append(f"{location}: missing keys {missing}")
            continue
        audio_id = str(record["audio_id"])
        if audio_id in seen_ids:
            errors.append(f"{location}: duplicate audio_id {audio_id!r}")
        seen_ids.add(audio_id)
        if record.get("synthetic") is not True:
            errors.append(f"{location}: synthetic must be true")
        if record.get("sample_rate") != SAMPLE_RATE:
            errors.append(f"{location}: sample_rate must be {SAMPLE_RATE}")
        if record.get("channels") != CHANNELS:
            errors.append(f"{location}: channels must be {CHANNELS}")
        if record.get("condition") not in {"clean", "noisy"}:
            errors.append(f"{location}: invalid condition {record.get('condition')!r}")
        else:
            conditions.add(str(record["condition"]))
        languages.add(str(record.get("language")))
        if not str(record.get("gold_transcript", "")).strip():
            errors.append(f"{location}: empty gold_transcript")
        duration = record.get("duration_sec")
        if (
            not isinstance(duration, (int, float))
            or not 0.5 <= float(duration) <= 120.0
        ):
            errors.append(f"{location}: invalid duration {duration!r}")
        file_ref = str(record.get("file", ""))
        clip_path = (out_dir / file_ref).resolve()
        try:
            clip_path.relative_to(out_dir.resolve())
        except ValueError:
            errors.append(f"{location}: file escapes audio directory")
            continue
        if check_files:
            if not clip_path.is_file():
                errors.append(f"{location}: clip file missing: {file_ref}")
            else:
                actual = "sha256:" + hashlib.sha256(clip_path.read_bytes()).hexdigest()
                if record.get("checksum") != actual:
                    errors.append(f"{location}: checksum mismatch for {file_ref}")
                try:
                    with wave.open(str(clip_path), "rb") as handle:
                        if handle.getframerate() != SAMPLE_RATE:
                            errors.append(f"{location}: WAV rate is not 16000")
                        if handle.getnchannels() != CHANNELS:
                            errors.append(f"{location}: WAV is not mono")
                        if handle.getsampwidth() != 2:
                            errors.append(f"{location}: WAV is not 16-bit PCM")
                except (wave.Error, OSError) as exc:
                    errors.append(f"{location}: invalid WAV {file_ref}: {exc}")
    if languages != {"bangla", "banglish", "english"}:
        errors.append(
            f"Expected bangla/banglish/english languages, got {sorted(languages)}"
        )
    if conditions != {"clean", "noisy"}:
        errors.append(f"Expected clean and noisy conditions, got {sorted(conditions)}")
    if config and config.get("count") != len(records):
        errors.append("generation_config.json count does not match manifest")
    if config and config.get("sample_rate") != SAMPLE_RATE:
        errors.append("generation_config.json sample_rate must be 16000")
    return errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate deterministic synthetic audio fixtures and manifest."
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--scenarios", type=Path, default=DEFAULT_SCENARIOS_DIR)
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate the existing manifest/config/clips instead of generating",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.validate:
        errors = validate_audio_dataset(args.out)
        if errors:
            for error in errors:
                print(f"error: {error}")
            return 1
        print("Audio dataset validation passed.")
        return 0
    records = generate_audio_dataset(
        out_dir=args.out,
        scenarios_dir=args.scenarios,
        count=args.count,
        seed=args.seed,
    )
    print(f"Generated {len(records)} audio clips in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
