# Synthetic Audio Fixtures (`data/audio/`)

This directory holds the **tracked manifest and generation configuration** for the
synthetic audio fixture dataset. WAV binaries are intentionally **gitignored**
(`data/audio/clips/`); regenerate them deterministically when needed.

## Files

| File | Tracked | Purpose |
|---|---|---|
| `manifest.jsonl` | yes | 36 clips with gold transcripts, language, condition, metadata, checksum |
| `generation_config.json` | yes | seed, engine, sample rate, conditions, limitations |
| `clips/aud-*.wav` | no (gitignored) | 16 kHz mono PCM WAV fixtures |

## Generate and Validate

```powershell
$env:PYTHONPATH = "src"
python scripts/generate_audio.py
python scripts/generate_audio.py --validate
```

## Honest Limitation

No offline Bangla TTS engine is assumed in the development environment. The
generated clips are deterministic **speech-like formant waveforms** derived from the
gold transcripts, not intelligible speech. They exist to test audio decoding,
format/sample-rate validation, condition grouping, and the ASR pipeline plumbing.
WER measured on these clips must **not** be reported as real Bangla ASR accuracy;
real TTS or recorded data can replace the clip files while keeping the manifest
schema.
