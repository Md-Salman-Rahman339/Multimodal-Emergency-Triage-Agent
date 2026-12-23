# 22 - Team Member 2 Guide

## Role: Speech Recognition, NLP and Patient Information Extraction

**Name:** [Full Name]  
**Estimated effort:** 92-112 person-hours  
**Primary ownership:** `src/triage/speech/`, `src/triage/nlp/`, `src/triage/llm/`,
ASR/extraction metric modules, synthetic text and audio datasets.

## 1. Responsibilities

1. Research Bangla ASR and document model choice/limitations.
2. Implement audio validation/preprocessing and faster-whisper adapter.
3. Evaluate transcription using WER (JiWER) with documented normalization.
4. Design/validate emergency extraction schema with Member 1's contracts.
5. Implement Bangla/Banglish normalization and regex baseline extractor.
6. Implement LLM structured extraction with provider-neutral client and Pydantic
   validation.
7. Preserve unknown fields as unknown; compute missing-field list.
8. Compare regex vs LLM vs hybrid by precision/recall/F1 and fabricated-value rate.
9. Build synthetic text corpus (~200) and audio subset (30-50) with manifest/labels.
10. Document model errors and limitations.

## 2. Learning Prerequisites (in order)

1. Python basics, typing, JSON, regex - https://docs.python.org/3/tutorial/
2. Pydantic models/validators - https://docs.pydantic.dev/latest/
3. Speech recognition concepts and Whisper - https://github.com/openai/whisper
4. faster-whisper API/options - https://github.com/SYSTRAN/faster-whisper
5. Bangla Unicode/text processing basics (normalization, digits, punctuation).
6. LLM structured outputs/JSON schema and function calling concepts -
   https://platform.openai.com/docs/ (only if OpenAI is selected; provider-neutral
   interface is required regardless).
7. WER and JiWER - https://github.com/jitsi/jiwer
8. Precision/recall/F1 with scikit-learn.
9. pytest fixtures/mocking.

Learn metrics math before implementing metric functions; write hand-calculated tests.

## 3. Technologies You Own

faster-whisper, NumPy (audio arrays), Pydantic, HTTPX (LLM adapter), JiWER,
scikit-learn, Pandas, pytest, optional audio decoder (`soundfile`/`ffmpeg`).
Keep provider-specific code isolated.

## 4. Expected Files

```text
src/triage/speech/
    __init__.py
    audio.py
    whisper_adapter.py
src/triage/nlp/
    __init__.py
    normalize.py
    regex_extractor.py
    extractor.py
src/triage/llm/
    __init__.py
    client.py
    provider_factory.py
    prompts.py
src/triage/evaluation/
    asr_metrics.py
    extraction_metrics.py
data/scenarios/text/*.jsonl
data/scenarios/splits.json
data/audio/manifest.jsonl        # audio files themselves are gitignored
scripts/generate_scenarios.py    # text/audio generation slice
tests/unit/test_asr.py
tests/unit/test_extraction.py
tests/unit/test_bangla_normalize.py
tests/evaluation/test_asr_metrics.py
tests/evaluation/test_extraction_metrics.py
docs/09_ASR_IMPLEMENTATION.md
docs/10_NLP_EXTRACTION.md
```

## 5. Input/Output Contracts

- **Input:** `AudioInput` (samples float32 mono 16kHz) or `text: str`.
- **Output ASR:** `TranscriptResult` (text, language, metadata, status, error).
- **Output extraction:** `PatientFields` (see [10_NLP_EXTRACTION.md](10_NLP_EXTRACTION.md))
  and `ExtractionResult` with raw output, errors, method.
- **LLM:** `LLMClient.complete_json(system, user, schema) -> BaseModel`.
- **Dependencies:** `core` models from M1; config from M1; audio manifests for tests.
- **Consumers:** M3 orchestrator and M4 evaluation.

## 6. Implementation Steps

### Step 1 - Dataset slice

1. Write a generator with fixed seed covering the seven categories, Bangla/Banglish,
   spelling variants, incomplete cases, template families, gold labels, split.
2. Review samples with a teammate; produce `REVIEW.md` notes and freeze split hash.
3. Generate or synthesize 30-50 audio clips (clean + noise conditions), write
   manifest with engine/voice/params and gold transcript; ensure audio is gitignored.

### Step 2 - Normalization and regex extractor

1. Implement `normalize.py` with ordered deterministic steps; unit tests for digits,
   whitespace, punctuation; original text untouched.
2. Build symptom/consciousness/breathing keyword maps (Bangla/Banglish/English) and
   age patterns; gazetteer aliases to graph nodes (coordinate with M4).
3. Explicit precedence for conflicts; never infer from absence; output
   `PatientFields` with `extraction_method="regex"`.
4. Unit tests including "fell" vs "unconscious", absent age, negation.

### Step 3 - LLM client and structured extraction

1. Define `LLMClient` protocol and `LLMError`.
2. Implement a provider adapter via HTTPX (base URL, key, model from settings) with
   timeouts and safe errors; parse JSON and validate against schema; reject extra
   keys.
3. Implement `nlp/extractor.py` with prompts that treat input as data, require
   null/unknown, forbid diagnosis/treatment, restrict symptom vocabulary.
4. Add hybrid merge with documented precedence and conflict flags.
5. Tests with fake LLM: valid response, malformed JSON, extra key, invented location,
   injection text; no network.
6. Optional slow test with real provider if credentials configured.

### Step 4 - ASR

1. `audio.py`: validation, decode, mono/resample 16k, duration/size limits, typed
   errors; tests with tiny generated WAV (can generate with `wave`/NumPy in tests).
2. `whisper_adapter.py`: lazy model load, cached, config model size; `transcribe`
   returns `TranscriptResult`; handle empty segments, exceptions, timing.
3. Tests with fake model object shaped like faster-whisper's return; optional slow
   real-model test.
4. Coordinate with M1 for `POST /api/emergency/audio` integration.

### Step 5 - Metrics

1. `asr_metrics.py`: normalization + JiWER WER; per-clip and aggregate; condition
   grouping; hand-calculated test.
2. `extraction_metrics.py`: per-field/class P/R/F1, exact-set, missing-field accuracy,
   fabricated-value rate, null handling; hand-calculated test.
3. CLI-friendly functions for M4's evaluation runner.

## 7. Testing Responsibilities

- Dataset validation: schema, labels consistent, leakage check across splits.
- Normalization/extraction tests incl. Banglish and incomplete inputs.
- WER/metrics exact fixtures with zero-division cases.
- Mocked LLM/ASR tests in CI; slow markers for real models.
- Ensure no fabricated values in any test fixture expectation.
- `ruff`, `ruff format --check`, `mypy`, `pytest` before PRs.

## 8. Documentation Responsibilities

- `09_ASR_IMPLEMENTATION.md` with model config, preprocessing, WER results once run.
- `10_NLP_EXTRACTION.md` with schema, prompts, vocabulary, error analysis.
- Data manifest/counts and label review notes.
- Update `project-status.md` only after verified implementation.
- Report measured dev/test metrics with config and n; write "not yet measured"
  otherwise.

## 9. Integration Responsibilities

- Provide `FakeASRService`/`FakeLLMClient` early in `tests/fakes.py` (or coordinate).
- Confirm `PatientFields` contract with M1 before coding.
- Expose metric functions for M4's runner and dashboard.
- Support M3 orchestrator and M1 audio endpoint integration.
- Record provider/model selection in `.env.example` notes/config docs when agreed.

## 10. Task List (Personal)

| ID | Task | Est. hrs | Depends |
|---|---|---:|---|
| M2-01 | Text scenario dataset + split + review | 10-12 | contracts |
| M2-02 | Synthetic audio dataset + manifest | 8-12 | M2-01 |
| M2-03 | Bangla normalization + tests | 6-8 | contracts |
| M2-04 | Regex baseline extractor + tests | 10-14 | M2-03 |
| M2-05 | LLM client protocol + fake | 4-6 | contracts |
| M2-06 | Provider adapter + prompts | 6-8 | M2-05 |
| M2-07 | Structured extractor + hybrid + tests | 8-10 | M2-04..06 |
| M2-08 | Audio validation/preprocess | 4-6 | M2-02 |
| M2-09 | faster-whisper adapter + tests | 8-10 | M2-08 |
| M2-10 | WER metrics + tests | 3-4 | M2-09 |
| M2-11 | Extraction metrics + tests | 3-4 | M2-04..07 |
| M2-12 | Error analysis + docs | 6-8 | all |
| M2-13 | Integration/viva support | 6-8 | all |

## 11. Presentation and Viva

Explain Whisper/faster-whisper principles, why pretrained, audio preprocessing,
Bangla normalization, regex vs LLM comparison, structured output validation,
unknown preservation, WER/P/R/F1 math with examples, synthetic audio limitations,
and prompt-injection handling in extraction.

## 12. Definition of Done

- Dataset generated/reviewed/split with manifest and hashes.
- ASR and extraction modules import and run offline with fakes; optional real tests
  documented.
- Metric functions tested with hand-calculated values.
- Dev metrics computed by a reproducible script; errors categorized.
- Docs updated with measured values only where actually run.
