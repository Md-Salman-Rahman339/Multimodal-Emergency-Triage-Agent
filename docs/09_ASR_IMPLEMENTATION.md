# 09 - ASR Implementation Guide

## 1. Objective

Convert synthetic Bangla audio uploads into transcript text using a **pretrained**
speech recognition model (faster-whisper), returning metadata and explicit failures.
No model training or fine-tuning. Owner: Member 2.

Current status: **Implemented and offline-tested (M2-02, M2-08, M2-09, M2-10).**
`src/triage/speech/audio.py` implements validation, 8/16/24/32-bit PCM WAV decoding,
mono mixing and 16 kHz resampling into the `AudioInput` contract;
`src/triage/speech/whisper_adapter.py` implements lazy cached `faster-whisper`
loading with typed failures. Real faster-whisper weights were **not downloaded or
run** in the offline verification environment; all ASR adapter tests use an mocked
model object. Synthetic audio fixtures are deterministic speech-like formant
waveforms (not intelligible TTS) documented in `data/audio/README.md`.

## 2. Background Concepts

### 2.1 Whisper in one paragraph

Whisper is an encoder-decoder transformer trained on multilingual speech. Audio is
converted to a log-Mel spectrogram (80 channels), the encoder produces hidden
representations, and the decoder autoregressively predicts text tokens (including
language/task tokens). It was trained on large-scale weakly supervised data, so it
already recognizes Bengali without project-specific training.

### 2.2 Why faster-whisper

- Reimplements Whisper inference with CTranslate2, giving faster CPU inference and
  lower memory than the original PyTorch implementation.
- Same model family and weights; exposes `language`, `task`, VAD filter, beam size,
  word timestamps.
- Python API returns segments with timestamps, text, and average log-probability.

### 2.3 Why not train from scratch or fine-tune

- Four-student AI Lab project has no labelled Bangla emergency audio and no GPU budget.
- Synthetic-only audio would make fine-tuning evidence weak or misleading.
- Evaluation of a pretrained model with measured WER is honest and reproducible.

## 3. Module Layout (Target)

```text
src/triage/speech/
    __init__.py
    audio.py             # validation + preprocessing
    whisper_adapter.py   # FasterWhisperAdapter implementing ASRService protocol
    types.py             # TranscriptResult (or in core/)
tests/unit/test_asr.py
```

## 4. Audio Validation and Preprocessing (`audio.py`)

Steps:

1. Check file exists and size <= configured limit (proposal 25 MB).
2. Check extension/MIME in allowlist (`wav`, `mp3`, `m4a`, `ogg`).
3. Load audio with a decoder library (proposal: `soundfile` for WAV; `pydub`/ffmpeg
   only if installed). Keep failure explicit if decoder unavailable.
4. Convert to mono float32; resample to 16 kHz.
5. Reject empty/too-short audio (< 0.5 s) or too-long (> 120 s) with typed errors.
6. Optional: trim leading/trailing silence; optional VAD filter passed to
   faster-whisper.
7. Return a normalized waveform array plus sample rate; never log raw audio bytes.

```python
@dataclass(frozen=True)
class AudioInput:
    samples: np.ndarray  # float32, mono, 16 kHz, shape (n,)
    sample_rate: int = 16000
    duration_sec: float
```

Security: treat uploaded files as untrusted; write temp files only under a controlled
directory with generated names; delete after processing; never execute audio metadata.

## 5. ASR Adapter Contract

```python
class ASRService(Protocol):
    def transcribe(
        self,
        audio: AudioInput,
        *,
        language: str | None = "bn",
        vad_filter: bool = False,
    ) -> TranscriptResult: ...
```

```python
class TranscriptResult(BaseModel):
    text: str
    language: str | None
    language_probability: float | None
    duration_sec: float
    runtime_ms: float
    model_name: str
    segments: list[TranscriptSegment] = []
    status: Literal["ok", "empty", "error"]
    error: str | None = None
```

`TranscriptSegment`: `start_sec`, `end_sec`, `text`, `avg_logprob` (optional).

### Implementation sketch

```python
class FasterWhisperAdapter:
    def __init__(
        self,
        model_size: str,
        device: str = "cpu",
        compute_type: str = "int8",
        model: Any | None = None,
    ) -> None:
        self._model_size = model_size
        self._model = model  # injected for tests
        self._device = device
        self._compute_type = compute_type

    def _get_model(self) -> Any:
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self._model_size,
                device=self._device,
                compute_type=self._compute_type,
            )
        return self._model

    def transcribe(
        self,
        audio: AudioInput,
        *,
        language: str | None = "bn",
        vad_filter: bool = False,
    ) -> TranscriptResult:
        model = self._get_model()
        t0 = time.perf_counter()
        segments, info = model.transcribe(
            audio.samples,
            language=language,
            task="transcribe",
            vad_filter=vad_filter,
            beam_size=5,
        )
        segs = list(segments)
        text = " ".join(s.text.strip() for s in segs).strip()
        runtime_ms = (time.perf_counter() - t0) * 1000
        ...
```

Notes:

- Lazy-load the model; cache it per process to avoid reloading per request.
- Model size comes from config (`WHISPER_MODEL_SIZE`, default `small`); allow
  `base`/`medium` depending on machine RAM. Record the actual model in metadata.
- Keep a `FakeASRService` in tests returning fixed transcripts.

## 6. Upload Endpoint Integration (owned by Member 1)

The API receives `multipart/form-data` with an audio file. It validates content type
and size, saves to a controlled temp path, calls the injected `ASRService`, and
returns transcript metadata. Contract details are in
[15_BACKEND_API_DESIGN.md](15_BACKEND_API_DESIGN.md).

## 7. Bangla-Specific Considerations

- Use `language="bn"` when the caller indicates Bangla; allowing auto-detect may
  misclassify Banglish or short clips.
- Whisper output may contain punctuation and spacing variations; normalization for
  evaluation is handled in WER computation (see section 8), not by mutating stored
  transcript silently.
- Numerals may appear as Bengali or Arabic digits; WER normalization should map them
  consistently.
- Code-switched Banglish may be transcribed inconsistently; document as a limitation
  and include in error analysis.
- Keep the original ASR transcript and operator edits separately in the database.

## 8. WER Evaluation

Word Error Rate:

```text
WER = (S + D + I) / N
```

where `S` = substitutions, `D` = deletions, `I` = insertions, `N` = number of
reference words. Lower is better; WER can exceed 1.0 for very poor hypotheses.

Use JiWER:

```python
from jiwer import wer, process_words


def compute_wer(reference: str, hypothesis: str) -> float:
    return float(wer(reference, hypothesis))
```

Before computing, decide and document normalization (applied identically to reference
and hypothesis):

- Unicode normalize (NFC), trim and collapse whitespace.
- Remove/normalize punctuation variants (danda `।`, commas, periods).
- Lowercase Latin transliteration.
- Normalize Bengali and Arabic digits to a common form.

Add a hand-calculated unit test: reference "a b c d", hypothesis "a x c" gives
S=1, D=1, I=0, N=4, WER=0.5.

### Metrics script (`src/triage/evaluation/asr_metrics.py`)

Inputs: manifest subset with `audio_id, gold_transcript, hypothesis`.
Outputs: per-clip WER, mean/median WER, counts by condition (clean/noisy), plus
metadata (model size, device, compute type, runtime).

## 9. Testing Plan

| Test | Type | Expected |
|---|---|---|
| WAV 16 kHz mono fixture decodes | unit | array shape/sample rate correct |
| Unsupported extension rejected | unit | typed validation error |
| Oversize file rejected | unit | typed validation error |
| Empty/too-short audio rejected | unit | typed validation error |
| Adapter with fake model returns transcript | unit | text + metadata |
| Adapter refuses silent failure | unit | `status="error"` with message |
| WER fixture hand-calculated | unit | exact value |
| Golden audio (optional, slow marker) | integration | WER <= recorded baseline? No threshold claimed until measured; assert transcription non-empty and log WER |
| API upload rejects bad type | api | 4xx error envelope |

Default CI runs offline unit tests with fake model; real-model tests are marked slow
and run locally.

## 10. Error Handling

- Model download/load failure -> `ASRUnavailableError`; API returns 503-style typed
  error; case may proceed only via text or operator edit.
- Empty transcript -> `status="empty"`; extraction returns all fields unknown; review
  required.
- Timeouts -> configurable limit; explicit error; no partial silent success.

## 11. Limitations to Document

- Synthetic TTS audio may be easier or harder than real noisy Bangla speech; results
  do not establish real-world accuracy.
- Regional accents, Banglish, overlapping speakers, and very short clips are hard.
- Pretrained model may hallucinate fluent text on silence/noise; VAD and empty checks
  mitigate but do not eliminate.
- WER on a small synthetic set has high variance; report sample size and per-clip
  results, not just one mean.

## 12. Implementation Notes (Member 2)

### 12.1 Implemented modules

- `src/triage/speech/audio.py`
  - `AudioInput(samples: float32 1D, sample_rate=16000, duration_sec)`.
  - `preprocess_audio(data: bytes, filename, *, max_mb=25, max_seconds=120)`.
  - `load_audio_file(path, *, max_mb, max_seconds)`.
  - Validates empty/oversize uploads (`PayloadTooLargeError`), allowed suffixes
    (`UnsupportedMediaTypeError`), WAV format/width/channels, minimum 0.5 s and
    configured maximum duration (`TriageValidationError`), and optional non-WAV
    decoding via `soundfile` (`ServiceUnavailableError` if unavailable).
  - Decodes 8/16/24/32-bit PCM WAV, mixes stereo to mono, linearly resamples to
    16 kHz and returns finite float32 samples.
- `src/triage/speech/whisper_adapter.py`
  - `FasterWhisperAdapter(model_size="small", device="cpu", compute_type="int8",
    model=None, beam_size=5, ...)`.
  - Lazy `faster_whisper.WhisperModel` loading, process-wide model cache keyed by
    `(model_size, device, compute_type)`, `clear_model_cache()` for tests.
  - `transcribe(audio: AudioInput | str | Path, *, language="bn", vad_filter=False)`
    returns `TranscriptResult` and accepts an `audio_ref` path string for Member 1/3
    integration.
  - Empty transcription -> `status="empty"`; model runtime failure -> typed
    `status="error"` with safe message; missing package -> `ServiceUnavailableError`.
- `src/triage/evaluation/asr_metrics.py`
  - `normalize_for_wer` (NFC, Bengali/Arabic-Indic digits -> ASCII, lowercase,
    punctuation -> spaces, whitespace collapse).
  - `word_error_counts`, `compute_wer` (JiWER; `None` for empty reference),
    `evaluate_clip`, `aggregate_wer`, `group_wer` (language/condition),
    `evaluate_manifest`.

### 12.2 Verified commands

```powershell
$env:PYTHONPATH = "src"
python scripts/generate_audio.py --validate
python -m pytest tests/unit/test_asr.py tests/evaluation/test_asr_metrics.py -q
python scripts/run_evaluation.py --manifest data/audio/manifest.jsonl \
  --hypotheses hypotheses.json
```

### 12.3 Model selection and resource requirements

- Default `WHISPER_MODEL_SIZE=small`, CPU `int8` compute type: reasonable accuracy for
  Bangla on a student laptop; expect roughly 1-2 GB RAM for `small` and CPU-only
  inference slower than real time on long clips. `base` is a lighter option;
  `medium` requires more RAM/compute. The model is loaded only on first `transcribe`
  call and cached for the process.
- No GPU is required and no model weights are committed.
- Real-model verification status: **not run offline** (weights not cached and no
  download performed during implementation). Mocked-model tests are the verified
  evidence; optional real smoke command:
  `python scripts/run_evaluation.py --manifest data/audio/manifest.jsonl --transcribe-model base`
  (requires `faster-whisper` installed and model weights available).

### 12.4 Known limitations

- The synthetic audio fixtures are formant waveforms for format/pipeline tests, not
  intelligible speech; WER on them must not be reported as real Bangla ASR accuracy.
- Non-WAV decoding requires the optional `soundfile` package; otherwise typed
  `ServiceUnavailableError` is returned.
- WER is word-level only; CER is not implemented or claimed.
- Synthetic fixture duration is 1.0-4.5 s; real recordings and regional accents remain
  unverified.
