# Member 2 Implementation Manual - Speech Recognition, Bangla/Banglish NLP, Extraction, LLM Integration and Evaluation

Project: Multimodal Emergency Triage Agent (Academic Simulation)
Branch: `salman`
Owner: Member 2 - Speech Recognition, NLP and Patient Information Extraction
Audit/implementation date: 2026-12-31

> **Academic simulation only.** This project is not a medical device and must not be
> used for real emergencies, diagnosis, treatment or dispatch. All datasets are
> synthetic. Unknown information is preserved as unknown; every recommendation
> requires human review.

---

## 1. Executive Overview

Member 2 implemented the complete offline-testable intake and extraction subsystem:

1. **Synthetic text dataset** (~200 multilingual emergency scenarios across 7
   categories, gold labels, family-isolated splits, review notes, hashes).
2. **Synthetic audio fixtures** (36 manifest entries: clean/noisy, 16 kHz mono WAV
   generator, gold transcripts, checksums; binaries gitignored).
3. **Bangla/Banglish normalization** (Unicode NFC, digit scripts, punctuation,
   whitespace, invisible characters, controlled abbreviation expansion; original
   preserved; idempotent).
4. **Deterministic regex extraction** (Bangla/Banglish/English symptom maps,
   negation-first matching, age, consciousness, breathing, graph location aliases,
   conflicts, uncertainty, missing fields).
5. **Provider-neutral LLM integration** (protocol, typed errors, HTTPX
   OpenAI-compatible adapter, prompts with untrusted-text delimiters, strict Pydantic
   validation, retries/timeouts, no secret leakage).
6. **Structured LLM extraction and hybrid merging** (source grounding, fabricated-value
   rejection, conservative precedence, conflict flags, deterministic fallback).
7. **Audio preprocessing and faster-whisper adapter** (validation, WAV PCM decoding,
   mono/16 kHz/float32, lazy cached model, typed failures, mocked-model tests).
8. **Evaluation metrics** (JiWER normalized WER per clip/aggregate/group; extraction
   per-field precision/recall/F1, exact match, missing-field accuracy,
   fabricated-value rate; reproducible CLI).

**Why each subsystem exists**

| Subsystem | Problem it solves |
|---|---|
| Synthetic datasets | No real patient data is allowed; we need reproducible, multilingual, labelled data with controlled splits. |
| Normalization | Bangla Unicode digits/punctuation/whitespace vary widely; canonical forms make matching deterministic. |
| Regex extractor | Offline, interpretable baseline and deterministic fallback when LLM is unavailable. |
| LLM adapter | Structured extraction can improve recall, but must be isolated, validated, and safe when unavailable. |
| Hybrid merge | Combines regex reliability with LLM extraction while rejecting invented facts and flagging conflicts. |
| Audio/ASR | Converts noisy emergency audio into `TranscriptResult` for the same extraction pipeline. |
| Metrics | Measures performance honestly with hand-calculated tests and fabricated-value tracking. |

**Relationships**

- **Member 1:** authoritative contracts in `triage.core.models/enums`, settings in
  `triage.config.settings`, storage/API. Member 2 reuses those contracts directly.
- **Member 3:** `TriageOrchestrator` consumes `ExtractorProtocol.extract(text)` and
  `ASRAdapterProtocol.transcribe(audio_ref, language=...)`; Member 2's
  `RegexExtractor`/`HybridExtractor` and `FasterWhisperAdapter` satisfy both.
- **Member 4:** evaluation runner consumes `evaluation.asr_metrics` and
  `evaluation.extraction_metrics`; `scripts/run_evaluation.py` provides a working
  reference runner and M2 integration tests use a real M3 orchestrator + real
  retriever with fake M4 services.

---

## 2. Complete Implementation Status (M2-01 to M2-13)

| Task ID | Original responsibility | Implemented functionality | Source files | Tests | Verification status |
|---|---|---|---|---|---|
| M2-01 | Text scenario dataset + split + review | 200 synthetic scenarios, 7 categories, 3 languages, variants, negation/uncertainty/conflicts, gold labels, dev/validation/test (138/30/32), hashes, `REVIEW.md` | `scripts/generate_scenarios.py`, `data/scenarios/` | `tests/unit/test_scenarios_dataset.py` | **Implemented, validated offline**; `validate_data.py` passes; labels pending human sign-off |
| M2-02 | Synthetic audio dataset + manifest | 36 manifest entries, clean/noisy, 16 kHz mono generator, gold transcripts, checksums, generation config, WAV binaries gitignored | `scripts/generate_audio.py`, `data/audio/manifest.jsonl`, `data/audio/generation_config.json`, `README.md` | `tests/unit/test_audio_dataset.py` | **Implemented offline**; engine is deterministic formant waveform, not intelligible TTS (documented limitation) |
| M2-03 | Bangla normalization + tests | NFC, digits, punctuation, whitespace, invisible chars, abbreviations, original preserved, idempotent, negation preserved | `src/triage/nlp/normalize.py` | `tests/unit/test_bangla_normalize.py` (23 tests) | **Implemented and tested** |
| M2-04 | Regex baseline extractor + tests | Multilingual keyword maps, languages, location aliases, age, consciousness, breathing, negation, uncertainty, conflicts, missing fields | `src/triage/nlp/regex_extractor.py` | `tests/unit/test_extraction.py` | **Implemented and tested** |
| M2-05 | LLM client protocol + fake | `LLMClient` protocol, typed errors, shared `FakeLLMClient` | `src/triage/llm/client.py`, `tests/fakes.py` | `tests/unit/test_llm_client.py` | **Implemented offline** |
| M2-06 | Provider adapter + prompts | HTTPX OpenAI-compatible adapter, settings wiring, retries/timeouts, typed errors, untrusted-text prompts, mocked transport tests | `src/triage/llm/provider_factory.py`, `prompts.py`, `config/settings.py` | `tests/unit/test_llm_client.py` | **Implemented and tested with mocked transport**; no real provider call |
| M2-07 | Structured extractor + hybrid + tests | Pydantic extraction, closed symptoms, source grounding, fabricated-value rejection, unknown preservation, hybrid merge/conflicts/fallback | `src/triage/nlp/extractor.py` | `tests/unit/test_extraction.py` | **Implemented and tested offline** |
| M2-08 | Audio validation/preprocess | Size/type/duration validation, 8/16/24/32-bit PCM WAV decode, mono, 16 kHz, float32, typed errors | `src/triage/speech/audio.py` | `tests/unit/test_asr.py` | **Implemented and tested offline** |
| M2-09 | faster-whisper adapter + tests | Lazy cached model, configurable size/device/compute/beam, language/VAD, empty/error handling, metadata, `audio_ref` support | `src/triage/speech/whisper_adapter.py` | `tests/unit/test_asr.py` | **Implemented; offline mocked-model tests pass; real weights NOT run** |
| M2-10 | WER metrics + tests | JiWER normalized WER, counts, per-clip, aggregate, language/condition groups, empty-reference handling | `src/triage/evaluation/asr_metrics.py` | `tests/evaluation/test_asr_metrics.py` | **Implemented and hand-calculated tests pass**; real ASR WER not measured |
| M2-11 | Extraction metrics + tests | Symptom/categorical P/R/F1, micro/macro, age/location exact, exact match, missing fields, fabricated rate, zero-division, method comparison | `src/triage/evaluation/extraction_metrics.py` | `tests/evaluation/test_extraction_metrics.py` | **Implemented and hand-calculated tests pass**; measured regex baseline on synthetic splits |
| M2-12 | Error analysis + docs | Implementation notes, measured regex metrics, required examples, limitations, reproducible commands | `docs/09_*`, `docs/10_*`, `docs/project-status.md`, this manual | `pytest` full suite | **Implemented**; LLM/hybrid real-data accuracy and real ASR WER are explicitly not measured |
| M2-13 | Integration/viva support | Shared fakes, `scripts/run_evaluation.py`, orchestrator/tool integration tests, viva Q&A | `tests/fakes.py`, `tests/integration/test_m2_pipeline.py`, this manual | Integration tests | **Implemented and verified offline** with M3 orchestrator/tools/real retriever; M4 services faked (M4 not implemented yet) |

---

## 3. Architecture and Data Flow

### 3.1 Text-only route

```mermaid
flowchart LR
    T[raw text] --> N[nlp.normalize\nnormalize_for_matching]
    N --> R[regex_extractor\nkeyword/alias/negation]
    N --> P[llm.prompts\ndelimited untrusted text]
    P --> C[LLMClient.complete_json]
    C --> V[Pydantic PatientFields\n+ closed symptoms]
    V --> G[source grounding\nreject fabricated fields]
    G --> H[HybridExtractor merge\nregex precedence + conflicts]
    R --> H
    H --> O[ExtractionResult\nPatientFields + errors + raw_output]
```

### 3.2 Audio route

```mermaid
flowchart LR
    A[audio_ref / bytes] --> V[preprocess_audio / load_audio_file]
    V --> AI[AudioInput\nmono float32 16 kHz]
    AI --> W[FasterWhisperAdapter\ntranscribe(audio_ref or AudioInput)]
    W --> TR[TranscriptResult\ntext, language, metadata, segments]
    TR --> N[normalize + extraction]
    N --> PF[PatientFields / ExtractionResult]
```

### 3.3 Integration topology

```mermaid
flowchart TB
    subgraph M1[Member 1]
      core[core.models / enums]
      settings[Settings]
      api[FastAPI / SQLite]
    end
    subgraph M2[Member 2]
      audio[speech.audio]
      asr[speech.whisper_adapter]
      norm[nlp.normalize]
      rex[nlp.regex_extractor]
      ext[nlp.extractor]
      llm[llm.client / provider_factory / prompts]
      metrics[evaluation.asr_metrics / extraction_metrics]
    end
    subgraph M3[Member 3]
      orch[agent.TriageOrchestrator]
      tools[agent.ToolRegistry]
      rag[rag.FAISSRetriever]
      safety[safety.DeterministicSafetyValidator]
    end
    core --> M2
    core --> M3
    settings --> llm
    api --> orch
    orch --> ext
    orch --> asr
    orch --> rag
    orch --> safety
    M4[Member 4 routing/resources/eval] --> orch
    metrics --> M4
```

---

## 4. Complete Source-Code Route Directory (Every Member 2 File)

| Task ID | File path | Purpose | Main classes/functions | Input | Output | Dependencies | How to use |
|---|---|---|---|---|---|---|---|
| M2-03 | `src/triage/nlp/normalize.py` | Deterministic Bangla/Banglish text normalization | `normalize_text`, `normalize_for_matching`, `NormalizedText`, `ABBREVIATIONS` | raw text | `NormalizedText(original, normalized)` or normalized string | stdlib only | `from triage.nlp import normalize_text, normalize_for_matching` |
| M2-03 | `tests/unit/test_bangla_normalize.py` | 23 normalization tests | pytest tests | - | - | pytest | `pytest tests/unit/test_bangla_normalize.py` |
| M2-04 | `src/triage/nlp/regex_extractor.py` | Keyword maps and deterministic extraction | `SYMPTOM_KEYWORDS`, `RegexExtractor`, `extract_fields`, `extract`, `load_location_aliases` | text | `ExtractionResult` | `core.models`, `core.enums`, `normalize` | `RegexExtractor().extract(text)` |
| M2-05/06/07 | `src/triage/nlp/extractor.py` | LLM + hybrid extraction, grounding, merge | `LLMExtractor`, `HybridExtractor`, `merge_extraction_results` | text + `LLMClient` | `ExtractionResult` | `llm.client`, `llm.prompts`, `regex_extractor`, `normalize` | `HybridExtractor(client).extract(text)` |
| M2-05 | `src/triage/llm/client.py` | Provider-neutral protocol and typed errors | `LLMClient`, `LLMError`, `LLMConfigurationError`, `LLMTimeoutError`, `LLMProviderError`, `LLMResponseError` | - | protocol/errors | `core.exceptions`, `pydantic` | Implement/supply `complete_json` |
| M2-06 | `src/triage/llm/provider_factory.py` | HTTPX OpenAI-compatible adapter/factory | `OpenAICompatibleLLMClient`, `create_llm_client` | `Settings` / request prompts | validated `BaseModel` | `httpx`, `settings`, `llm.client` | `client = create_llm_client(Settings())` |
| M2-06 | `src/triage/llm/prompts.py` | Extraction system/user prompt + delimiter sanitization | `EXTRACTION_SYSTEM_PROMPT`, `build_extraction_user_prompt`, `sanitize_untrusted_text`, `ALLOWED_SYMPTOM_CODES` | raw text | prompt strings | re | Call when invoking LLM |
| M2-05/13 | `src/triage/llm/__init__.py` | Public LLM exports | re-exports | - | - | - | `from triage.llm import create_llm_client` |
| M2-08 | `src/triage/speech/audio.py` | Audio validation, decoding, mono/16 kHz | `AudioInput`, `preprocess_audio`, `load_audio_file` | bytes/filename or path | `AudioInput` | numpy, stdlib wave, core exceptions | `preprocess_audio(data, "a.wav")` |
| M2-09 | `src/triage/speech/whisper_adapter.py` | Lazy cached faster-whisper adapter | `FasterWhisperAdapter`, `clear_model_cache` | `AudioInput` / path string | `TranscriptResult` | `audio.py`, core models, optional `faster_whisper` | `FasterWhisperAdapter(...).transcribe(path, language="bn")` |
| M2-08/09 | `src/triage/speech/__init__.py` | Public speech exports | re-exports | - | - | - | `from triage.speech import preprocess_audio, FasterWhisperAdapter` |
| M2-10 | `src/triage/evaluation/asr_metrics.py` | Normalized WER with JiWER | `normalize_for_wer`, `word_error_counts`, `compute_wer`, `evaluate_clip`, `aggregate_wer`, `group_wer`, `evaluate_manifest` | reference/hypothesis | counts/floats/reports | `jiwer` | `compute_wer("a b c d", "a x c")` |
| M2-11 | `src/triage/evaluation/extraction_metrics.py` | Field metrics, exact/missing/fabricated | `extraction_report`, `symptom_metrics`, `classification_metrics`, `age_metrics`, `location_metrics`, `missing_field_metrics`, `fabricated_value_metrics`, `exact_match_metrics`, `compare_extraction_methods`, `precision_recall_f1`, `safe_divide` | gold/pred `PatientFields` lists | report dict | `core.models/enums` | `extraction_report(gold, pred)` |
| M2-05/13 | `tests/fakes.py` | Shared offline fakes (plus existing M1 fakes) | `FakeASRService`, `FakeLLMClient`, `FakeOrchestrator`, `TestBackend` | config | protocol-shaped fakes | core models, speech.AudioInput | Import in tests; no network |
| M2-01/02/13 | `scripts/generate_scenarios.py` | Deterministic scenario generator/split/review/hashes | `generate_scenarios`, `write_all_splits`, `assign_splits`, `main` | seed/count | JSONL/splits/REVIEW | stdlib | `python scripts/generate_scenarios.py` |
| M2-02/13 | `scripts/generate_audio.py` | Synthetic WAV fixture + manifest generator/validator | `generate_audio_dataset`, `validate_audio_dataset`, `main` | scenarios/seed | WAVs + manifest/config | numpy, stdlib wave | `python scripts/generate_audio.py [--validate]` |
| M2-12/13 | `scripts/run_evaluation.py` | Reproducible extraction/WER evaluation runner | `evaluate_extraction_split`, `evaluate_wer_hypotheses`, `transcribe_manifest`, `main` | split/manifest/hypotheses | JSON report | nlp, evaluation, speech | `python scripts/run_evaluation.py --split dev` |
| M2-10/11 | `src/triage/evaluation/__init__.py` | Integration re-exports (M2 additions) | re-exports | - | - | - | `from triage.evaluation import extraction_report, compute_wer` |
| M2-01 | `data/scenarios/README.md`, `REVIEW.md`, `splits.json`, `text/*.jsonl` | Dataset documentation/manifest/splits | - | - | 200 scenarios | - | Validate with `scripts/validate_data.py` |
| M2-02 | `data/audio/README.md`, `manifest.jsonl`, `generation_config.json` | Audio manifest/config/docs | - | - | 36 manifest rows | - | Validate with `generate_audio.py --validate` |
| M2-01/02 | `scripts/validate_data.py` (existing M1 script) | Graph+scenarios+protocols validation | `DatasetValidator`, `validate_dataset` | data dir | report/exit code | stdlib | `python scripts/validate_data.py` |
| M2-13 | `tests/unit/test_scenarios_dataset.py` | Dataset schema/leakage/reproducibility tests | pytest | - | - | pytest | Run with pytest |
| M2-13 | `tests/unit/test_audio_dataset.py` | Audio manifest/generation/validation tests | pytest | - | - | pytest | Run with pytest |
| M2-13 | `tests/unit/test_llm_client.py` | Adapter/prompt/security tests | pytest | - | - | httpx MockTransport | Run with pytest |
| M2-13 | `tests/unit/test_extraction.py` | Regex/LLM/hybrid tests | pytest | - | - | pytest | Run with pytest |
| M2-13 | `tests/unit/test_asr.py` | Audio/whisper tests | pytest | - | - | pytest | Run with pytest |
| M2-13 | `tests/evaluation/test_asr_metrics.py` | WER hand-calculated tests | pytest | - | - | pytest | Run with pytest |
| M2-13 | `tests/evaluation/test_extraction_metrics.py` | Extraction metric hand-calculated tests | pytest | - | - | pytest | Run with pytest |
| M2-13 | `tests/integration/test_m2_pipeline.py` | M2+M3 orchestrator/tool/eval integration | pytest | - | - | pytest, M3 modules | Run with pytest |
| M2-12/13 | `docs/09_ASR_IMPLEMENTATION.md`, `docs/10_NLP_EXTRACTION.md`, `docs/project-status.md`, `docs/m2_architecture.md`, `docs/m2_repository_inspection.md`, `docs/member_2_readme.md` | Documentation/viva | - | - | - | - | Read/reference |
| M2 config | `pyproject.toml`, `.env.example`, `.gitignore` | Mypy overrides/LLM settings env/audio ignore rules | - | - | - | - | See setup below |

---

## 5. Individual Module Documentation

### 5.1 `speech/audio.py`

- **Why:** Never feed raw untrusted audio bytes to Whisper; validate and standardize.
- **What:** `AudioInput` frozen dataclass (1D float32, 16 kHz, finite, duration
  auto-computed); constants (`TARGET_SAMPLE_RATE=16000`, `MIN_AUDIO_SECONDS=0.5`,
  defaults 25 MB/120 s, allowed suffixes/content types).
- **Important functions:** `preprocess_audio(data, filename, *, max_mb, max_seconds)`;
  `load_audio_file(path, *, max_mb, max_seconds)`; internal `_validate_upload`,
  `_decode_wav`, `_to_mono`, `_resample_to_target`, `_decode_with_soundfile`.
- **Input/output:** bytes+filename or path -> `AudioInput`.
- **Errors:** empty/short/long/invalid WAV -> `TriageValidationError`; oversize ->
  `PayloadTooLargeError`; bad extension -> `UnsupportedMediaTypeError`; non-WAV without
  optional `soundfile` -> `ServiceUnavailableError`.
- **Usage:**
  ```python
  from triage.speech import preprocess_audio

  audio = preprocess_audio(wav_bytes, "sample.wav", max_mb=25, max_seconds=120)
  print(audio.samples.shape, audio.sample_rate, audio.duration_sec)
  ```
- **Dependencies:** numpy, stdlib `wave`/`io`, core exceptions.
- **Tests:** `tests/unit/test_asr.py` (mono, stereo/8 kHz resample, 8-bit, rejections,
  contract validation, file loading).

### 5.2 `speech/whisper_adapter.py`

- **Why:** Lazy, cached, injectable ASR with typed failures and M3-compatible
  `audio_ref` handling.
- **What:** `FasterWhisperAdapter(model_size="small", device="cpu",
  compute_type="int8", model=None, beam_size=5, max_upload_mb=25,
  max_audio_seconds=120, language="bn")`; process cache `_MODEL_CACHE`;
  `clear_model_cache()`.
- **Contract:** `transcribe(audio: AudioInput | str | Path, *, language="bn",
  vad_filter=False) -> TranscriptResult`.
- **Error handling:** missing `faster_whisper` or model-load failure ->
  `ServiceUnavailableError`; runtime transcription failure -> `TranscriptResult(
  status="error", error="transcription_failed")`; empty text -> `status="empty"`.
- **Usage:**
  ```python
  from triage.speech import FasterWhisperAdapter

  adapter = FasterWhisperAdapter(model_size="small", device="cpu", compute_type="int8")
  result = adapter.transcribe("data/audio/clips/aud-0001.wav", language="bn")
  ```
- **Tests:** `test_faster_whisper_adapter_*` in `test_asr.py` (mocked fake model,
  empty/error results, cache/lazy import, missing package).

### 5.3 `nlp/normalize.py`

- **Why:** Canonicalize Unicode/digits/punctuation/whitespace without destroying
  negation or meaning.
- **Important:** `normalize_text(text, *, expand_abbreviations=False)` ->
  `NormalizedText(original, normalized)`; `normalize_for_matching(text)` -> lowercase,
  abbreviation-expanded normalized string; `ABBREVIATIONS` mapping (`y/o`, `yr`, `yrs`,
  `hosp`, `amb`).
- **Properties:** NFC, CRLF/CR->LF, zero-width/BOM removal, Bengali/Arabic-Indic/
  Extended Arabic-Indic digits->ASCII, punctuation variants, repeated marks collapse,
  whitespace collapse, original untouched, idempotent, negation/uncertainty words
  preserved.
- **Usage:**
  ```python
  from triage.nlp import normalize_text

  result = normalize_text("রোগীর বয়স ২৫ বছর। শ্বাস নিতে কষ্ট হচ্ছে না।")
  print(result.original)  # exactly input
  print(result.normalized)  # "রোগীর বয়স 25 বছর। শ্বাস নিতে কষ্ট হচ্ছে না।" (NFC)
  ```
- **Tests:** 23 in `test_bangla_normalize.py`.

### 5.4 `nlp/regex_extractor.py`

- **Why:** Offline deterministic baseline, safety fallback, interpretable keyword maps.
- **What:** `SYMPTOM_CODES` (14 closed codes), `SYMPTOM_KEYWORDS` multilingual
  variants, consciousness/breathing/age pattern tuples, uncertainty patterns,
  `SYMPTOM_NEGATION_PREFIX_RE`/`SUFFIX_RE`, `load_location_aliases` (reads
  `data/graph/location_aliases.json`), `extract_fields(text, *, aliases_path=None)`,
  `RegexExtractor.extract(text)`.
- **Precedence/negation:** negated-unconscious -> conscious; negated-conscious/
  unconscious symptoms -> unconscious; negated difficulty -> normal; negated normal ->
  difficult; explicit conflicting statements keep conservative/severe value and record
  `conflict:*` in `ExtractionResult.errors`; negated symptoms (including Banglish
  `nei/nai/na/noy/noi`) are removed from `reported_symptoms`.
- **Output:** `ExtractionResult(fields=PatientFields(extraction_method="regex",
  confidence=None), raw_output={"uncertainty_detected": bool}, errors=[...])`.
- **Tests:** `test_extraction.py` required examples, variants, negation, conflicts,
  age validation, missing fields, custom aliases.

### 5.5 `nlp/extractor.py`

- **Why:** Safe LLM extraction and deterministic hybrid merge.
- **What:** `LLMExtractor(llm_client, *, aliases_path=None)`; `_ground_llm_fields`;
  `merge_extraction_results`; `HybridExtractor(llm_client, *, regex_extractor=None,
  aliases_path=None)`.
- **Grounding:** symptoms must be in closed vocabulary and regex-grounded; age must
  equal explicit regex age; location regex alias is authoritative, LLM cannot set
  `location_node_id`; consciousness/breathing must be regex-supported; rejections and
  conflicts are `rejected:*`/`conflict:*` errors. Unknowns remain unknown; missing
  fields are auto-derived by `PatientFields`.
- **Hybrid:** regex explicit values preserved; LLM fills missing; severity precedence
  for consciousness (`UNCONSCIOUS` > `CONSCIOUS` > `UNKNOWN`) and breathing
  (`ABSENT` > `DIFFICULT` > `NORMAL` > `UNKNOWN`); any LLM exception falls back to
  regex with `llm_failed:<code>` and `extraction_method="hybrid"`.
- **Usage:**
  ```python
  from triage.nlp import HybridExtractor
  from triage.llm import create_llm_client
  from triage.config.settings import Settings

  extractor = HybridExtractor(create_llm_client(Settings()))
  result = extractor.extract("Mirpur 10, age 30, fever")
  ```
- **Tests:** LLM/hybrid/fabrication/injection/fallback tests in `test_extraction.py`.

### 5.6 `llm/client.py`

- **What:** `LLMClient` Protocol with `complete_json(*, system, user,
  schema: type[TModel]) -> TModel`; `LLMError(TriageError)` and subclasses
  `LLMConfigurationError`, `LLMTimeoutError`, `LLMProviderError`, `LLMResponseError`.
- **Why:** NLP code never imports a vendor SDK; provider-specific logic isolated.
- **Tests:** `test_llm_client.py`.

### 5.7 `llm/provider_factory.py`

- **What:** `OpenAICompatibleLLMClient(...)` (also exported as `LLMProviderClient`);
  `create_llm_client(settings, *, transport=None)`.
- **Config:** `Settings.llm_provider`, `llm_model`, `llm_api_key` (SecretStr),
  `llm_base_url` (default `https://api.openai.com/v1`),
  `llm_timeout_seconds` (1-300, default 30), `llm_max_retries` (0-5, default 2).
- **Behaviour:** POSTs `{base_url}/chat/completions` with system/user messages,
  temperature 0, `response_format={"type":"json_object"}`; retries transient HTTP
  (408/409/425/429/5xx) and timeouts with bounded backoff; parses JSON content
  (strips Markdown fences), validates strictly with Pydantic (`extra="forbid"` via
  core models); errors never contain API keys or raw provider bodies.
- **Placeholder rejection:** provider `provider-neutral`/`replace-me`, model
  `replace-me`, missing/`replace-me` key -> `LLMConfigurationError`.
- **Tests:** mocked `httpx.MockTransport` only; no network.

### 5.8 `llm/prompts.py`

- **What:** `EXTRACTION_SYSTEM_PROMPT`, `ALLOWED_SYMPTOM_CODES/List`,
  `UNTRUSTED_TEXT_START/END`, `sanitize_untrusted_text`,
  `build_extraction_user_prompt`.
- **Safety:** neutralizes delimiter tokens, labels and repeated angle brackets; tells
  model to treat delimited content as data, preserve unknowns/negation, use closed
  symptoms, never diagnose/treat, return JSON only.
- **Tests:** delimiter/injection tests in `test_llm_client.py` and
  `test_extraction.py`.

### 5.9 `evaluation/asr_metrics.py`

- **Functions:** `normalize_for_wer`, `word_error_counts`, `compute_wer` (`None` for
  empty reference), `evaluate_clip`, `aggregate_wer` (mean/median/min/max/corpus WER),
  `group_wer` (by language/condition), `evaluate_manifest`.
- **Policy:** NFC, digits→ASCII, lowercase, punctuation→space, whitespace collapse;
  **word-level WER only** (not CER).
- **Tests:** hand-calculated 0.5/insertion/deletion/substitution/empty/reference
  normalization/grouping/manifest in `test_asr_metrics.py`.

### 5.10 `evaluation/extraction_metrics.py`

- **Functions:** `precision_recall_f1`, `safe_divide`, `symptom_metrics`,
  `classification_metrics`, `consciousness_metrics`, `breathing_metrics`,
  `age_metrics`, `location_metrics`, `missing_field_metrics`,
  `fabricated_value_metrics`, `exact_match_metrics`, `extraction_report`,
  `compare_extraction_methods`.
- **Fabricated-value definition:** predicted non-missing value when gold is
  missing/unknown (or predicted symptom code absent from gold); rate = fabricated /
  total predicted non-missing values; zero predictions -> 0.0.
- **Zero-division:** all denominators guarded (`safe_divide` -> 0.0); hand-calculated
  tests in `test_extraction_metrics.py`.

### 5.11 `tests/fakes.py`

- `FakeASRService` returns fixed `TranscriptResult`, records calls, optional
  `raise_error`, accepts `AudioInput | str`.
- `FakeLLMClient` returns schema-validated configured response (dict/model/factory),
  records calls, `.failing(error)` helper, optional error injection.
- Existing `FakeOrchestrator`/`TestBackend` unchanged for M1 tests.

---

## 6. Installation and Setup

```powershell
# From repository root (Windows PowerShell)
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# Or minimal runtime + eval tools:
.venv\Scripts\python.exe -m pip install -e ".[eval]"
```

- **Python:** 3.10-3.12 (verified with 3.12.7). `pyproject.toml` requires
  `>=3.10,<3.13`.
- **Required runtime deps for M2 offline:** `pydantic`, `pydantic-settings`, `httpx`,
  `numpy`, `jiwer` (evaluation).
- **Optional ASR:** `faster-whisper` (lazy; only needed for real transcription) and
  `soundfile` (only for non-WAV decoding). Mypy overrides ignore missing optional
  imports for `sentence_transformers`, `faster_whisper`, `soundfile`.
- **CPU/model config:** `WHISPER_MODEL_SIZE=small|base|medium` (default `small`);
  adapter constructor exposes `device="cpu"`, `compute_type="int8"`; no GPU needed.
- **LLM env variables (`.env`, never commit):**
  ```text
  LLM_PROVIDER=openai-compatible        # any non-placeholder provider label
  LLM_MODEL=your-model-name
  LLM_API_KEY=your-secret-key
  LLM_BASE_URL=https://api.openai.com/v1
  LLM_TIMEOUT_SECONDS=30
  LLM_MAX_RETRIES=2
  ```
  Keep placeholders (`provider-neutral`, `replace-me`) for offline mode; factory
  refuses to create a client until all are configured.
- **Audio requirements:** 16 kHz mono float32 internally; accepted uploads
  `.wav/.mp3/.m4a/.ogg`, max 25 MB / 120 s by default; minimum 0.5 s.

---

## 7. How to Execute Everything

All commands verified from repository root (PowerShell; set `PYTHONPATH=src`):

```powershell
$env:PYTHONPATH = "src"

# Data generation/validation
python scripts/generate_scenarios.py
python scripts/validate_data.py
python scripts/generate_audio.py
python scripts/generate_audio.py --validate

# Focused test suites
python -m pytest tests/unit/test_bangla_normalize.py -q
python -m pytest tests/unit/test_extraction.py -q
python -m pytest tests/unit/test_asr.py -q
python -m pytest tests/unit/test_llm_client.py -q
python -m pytest tests/evaluation/test_asr_metrics.py -q
python -m pytest tests/evaluation/test_extraction_metrics.py -q
python -m pytest tests/unit/test_scenarios_dataset.py tests/unit/test_audio_dataset.py -q
python -m pytest tests/integration/test_m2_pipeline.py -q

# Full suite and quality gates
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy

# Evaluation
python scripts/run_evaluation.py --split dev
python scripts/run_evaluation.py --split validation
python scripts/run_evaluation.py --split test
# WER with a hypotheses JSON mapping audio_id -> hypothesis text
python scripts/run_evaluation.py --manifest data/audio/manifest.jsonl --hypotheses hypotheses.json

# Optional real-model ASR (requires faster-whisper + cached weights; NOT run offline)
python scripts/run_evaluation.py --manifest data/audio/manifest.jsonl --transcribe-model base

# Optional real LLM extraction (requires configured .env; no credentials used here)
# Use HybridExtractor(create_llm_client(Settings())) in a script/test; default CI uses fakes.
```

Real-model tests are **not** in the default suite; default suite is fully offline.

---

## 8. Dataset Documentation

- **Categories (7):** `road_accident`, `cardiac`, `breathing`, `injury`,
  `unconscious`, `minor`, `incomplete`.
- **Languages:** `bangla`, `banglish`, `english`.
- **Counts:** 200 scenarios; dev 138, validation 30, test 32. `dev` is the training
  split name required by `scripts/validate_data.py`.
- **Schema:** `scenario_id`, `template_family`, `split`, `category`,
  `language_variant`, `text`, `gold`, `notes`, `synthetic: true`; `gold` has
  `location_text`, `location_node_id`, `reported_symptoms`, `age_years`,
  `consciousness`, `breathing`, `missing_fields` (must match derived values).
- **Leakage prevention:** splits assigned by `template_family`; no family appears in
  more than one split; no duplicate text within/across splits; verified by
  `tests/unit/test_scenarios_dataset.py`.
- **Synthetic generation:** fixed seed `20261228`; rerun reproduces exact hashes in
  `data/scenarios/splits.json`; no real PII (validator checks phone/email/long-id
  patterns).
- **Human review:** `data/scenarios/REVIEW.md` lists sampling/review procedure and
  remains unchecked pending second-member review; split hashes are frozen now.
- **Audio manifest:** 36 clips, 12 per language; alternating clean/noisy; fields:
  `audio_id`, `file`, `source_scenario_id`, `gold_transcript`, `language`,
  `condition`, `duration_sec`, `sample_rate=16000`, `channels=1`,
  `format=wav/pcm_s16le`, `engine=deterministic_formant`, `engine_version`, `voice`,
  `parameters`, `synthetic`, `checksum`. WAV files under `data/audio/clips/` are
  gitignored.
- **Limitations:** template-driven text; fixed Banglish spelling pool; deterministic
  formant waveforms are not intelligible speech; ambiguous/contradictory families
  intentionally preserve unknowns/conflicts; labels need human sign-off.

---

## 9. Extraction Methodology

1. **Normalize** with `normalize_for_matching` (NFC, digits→ASCII, lower, whitespace,
   abbreviations). Original string is never mutated.
2. **Regex baseline:** longest/word-bounded keyword spans; symptom negation checked on
   prefix/suffix windows (`no/not/without/denies`, Bangla `নেই/নাই/না`, Banglish
   `nei/nai/na/noy/noi`); consciousness/breathing checked in precedence order
   (negated-unconscious -> negated-conscious/unconscious -> positive); age patterns
   validated 0-120; location aliases matched longest-first with ASCII boundaries.
3. **Conflicts:** explicit contradictory statements keep the more severe/conservative
   value and add errors such as `conflict:consciousness`, `conflict:breathing`,
   `conflict:age`, `conflict:location`, `conflict:symptom:<code>`; multiple ages ->
   age `None` + `conflict:age`.
4. **Unknowns:** absence yields `None`/`UNKNOWN`/`[]`; `PatientFields` derives
   `missing_fields`.
5. **LLM structured extraction:** `LLMExtractor` calls `complete_json` with
   `PatientFields` schema and delimited untrusted text; then `_ground_llm_fields`
   rejects unsupported symptoms and all ungrounded age/location/consciousness/
   breathing values, ignores LLM `location_node_id` and confidence, recomputes
   missing fields.
6. **Hybrid:** `merge_extraction_results` unions symptoms canonically, preserves
   regex location/age, merges consciousness/breathing severity with conflict errors,
   sets `extraction_method=hybrid`; any provider exception falls back to regex with
   `llm_failed:<code>`.
7. **Prompt injection:** delimiter sanitization, system rules, post-validation
   grounding; injection text cannot set approval status or fabricate fields.

Real examples from tests (see `tests/unit/test_extraction.py`):

- `He fell down.` -> `consciousness=unknown`, `reported_symptoms=[]`, all missing
  fields preserved.
- `He is unconscious.` -> `unconscious`; `He is not unconscious.` -> `conscious`.
- `বাবার বয়স জানা নেই।` -> `age_years=None`.
- `শ্বাস নিতে কষ্ট হচ্ছে না।` -> `breathing=normal`, no `breathing_difficulty`
  symptom.
- `বুকে ব্যথা নেই।` / `matha byatha nei` -> no symptom.
- `মিরপুর ১০ ... ৬৫ বছরের ... বুকে ব্যথা` -> `location_node_id=mirpur_10`,
  `age_years=65`, `reported_symptoms=['chest_pain']`.
- Fake LLM returning age/location/symptoms/consciousness/breathing for `He fell down.`
  -> every value rejected with `rejected:*` errors.
- Fake LLM conflicting age 60/consciousness unconscious on text stating age 30 and
  conscious -> regex values retained + `conflict:age_years`/`conflict:consciousness`.
- Fake LLM timeout -> regex fields returned with `llm_failed:llm_timeout`.

---

## 10. Speech Recognition Methodology

- **Whisper (high level):** encoder-decoder transformer trained on multilingual
  weakly supervised speech; audio becomes log-Mel features, encoder produces hidden
  states, decoder autoregressively predicts text tokens with language detection.
- **faster-whisper:** CTranslate2 reimplementation of Whisper inference; CPU int8 is
  faster/lower-memory; returns segment iterators with start/end/text/avg_logprob and
  info (language, language_probability, duration).
- **Model config:** lazy import of `faster_whisper.WhisperModel`, cached per
  `(model_size, device, compute_type)`; default `small`/`cpu`/`int8`; beam size 5;
  language default `bn`; optional VAD filter. Resource note: `small` ~1-2 GB RAM CPU;
  `base` lighter; `medium` heavier; no GPU required.
- **Preprocessing:** validate size/extension, decode WAV PCM (8/16/24/32-bit),
  stereo->mono mean, linear resample to 16 kHz, float32 clipped/validated, duration
  bounds 0.5-120 s.
- **WER:** normalized word-level `(S+D+I)/N` through JiWER; empty reference -> `None`;
  corpus WER weights by reference words; per-clip mean/median also reported; grouping
  by language/condition.
- **Common Bangla ASR limitations:** code-switched Banglish, regional accents,
  punctuation/spacing variation, digit script variation, hallucination on noise/silence,
  TTS/recorded domain mismatch, small synthetic sample variance.
- **Verification boundary:** only mocked-model and audio-preprocessing tests were run
  offline; real faster-whisper weights were not downloaded and real WER is
  **not yet measured**.

---

## 11. Evaluation and Results

**Measured (2026-12-31, synthetic dataset, regex baseline only):**

| Split | n | Exact match | Symptom micro P | Symptom micro R | Symptom F1 | Missing exact | Fabricated rate | Age exact | Consciousness acc | Breathing acc | Location node acc |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| dev | 138 | 0.638 | 0.867 | 1.000 | 0.929 | 0.826 | 0.051 | 1.000 | 0.928 | 0.884 | 1.000 |
| validation | 30 | 0.867 | 0.925 | 1.000 | 0.961 | 0.967 | 0.026 | 1.000 | 1.000 | 0.967 | 1.000 |
| test | 32 | 0.750 | 0.878 | 1.000 | 0.935 | 0.938 | 0.040 | 1.000 | 1.000 | 0.906 | 1.000 |

- Produced by `python scripts/run_evaluation.py --split <split>`; metric functions
  verified by hand-calculated tests.
- Symptom false positives are mostly the documented dataset label-convention overlap
  (breathing-status phrase also triggers `breathing_difficulty` symptom); exact match
  reflects deliberate ambiguous/contradictory synthetic families.
- **LLM-only / hybrid real-model accuracy:** **Not yet measured.** Offline fake-LLM
  tests verify strict validation/grounding/fallback only; no provider credentials or
  network calls were used.
- **Real ASR WER:** **Not yet measured.** Synthetic audio fixtures are deterministic
  formant waveforms, not intelligible speech; WER on them measures plumbing/formatting
  only.
- Known WER on fixtures with gold transcripts as hypotheses is 0.0 by construction and
  is **not** an ASR performance result.

---

## 12. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `TriageValidationError: Invalid WAV` / truncated | corrupt or non-RIFF bytes with `.wav` suffix | export valid PCM WAV (16 kHz mono recommended) |
| `UnsupportedMediaTypeError` | extension not `.wav/.mp3/.m4a/.ogg` or missing extension | rename/convert; provide filename with suffix |
| `ServiceUnavailableError` decoding mp3/m4a/ogg | `soundfile` not installed | install `soundfile`/ffmpeg or convert to WAV |
| `Audio is too short/too long` | outside 0.5 s or `max_audio_seconds` | trim/extend or configure limits |
| Sample-rate issues after ASR | non-16 kHz input | `preprocess_audio` resamples; verify input channels are mono/stereo PCM |
| Empty transcription | silent/noise audio or fake model returns no segments | check VAD/audio; status `empty` requires review |
| `ServiceUnavailableError` faster-whisper | package not installed or model load failed | `pip install faster-whisper`; check model cache/network/disk |
| LLM timeout | provider slow/unreachable | increase `LLM_TIMEOUT_SECONDS`; retries; typed `LLMTimeoutError` |
| LLM JSON invalid / schema error | model returned prose/fenced/invalid fields | adapter strips fences; use strict JSON prompt/model; `LLMResponseError` |
| Extra-key Pydantic error | model returned unknown fields | required by design; prompt/model must return exact schema keys |
| Missing env variables | placeholders in `.env` | configure `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, optional `LLM_BASE_URL` |
| Bangla Unicode mismatch | composed vs decomposed forms/digits | use `normalize_text`/`normalize_for_matching` (NFC + digits) |
| Dataset validation fails | missing scenarios/splits or duplicate text/family leakage | rerun `scripts/generate_scenarios.py`; run `scripts/validate_data.py` |
| Audio manifest validation fails | clips missing (gitignored) or wrong manifest | run `python scripts/generate_audio.py`; validate `--validate` |
| Test failures with `python` vs `.venv` | wrong interpreter/deps missing | use `.venv\Scripts\python.exe` and `PYTHONPATH=src` |
| Mypy cannot find `faster_whisper`/`soundfile` | optional deps not installed | expected; `pyproject.toml` mypy overrides cover optional imports |

---

## 13. Integration Guide

### 13.1 Member 1 (contracts/settings/storage/API)

Use shared models directly; do not redefine fields:
```python
from triage.core.models import PatientFields, ExtractionResult, TranscriptResult
from triage.core.enums import ExtractionMethod
```

- `PatientFields.missing_fields` is auto-derived; constructing with stale explicit
  missing fields raises validation error.
- API audio handler passes a temporary file path as `CaseRecord.audio_ref`; M3
  orchestrator passes it to `FasterWhisperAdapter.transcribe(audio_ref, language="bn")`
  which validates/decodes it inside the call before M1 deletes the file.
- `Settings` was extended backward-compatibly with `llm_base_url`,
  `llm_timeout_seconds`, `llm_max_retries`; existing defaults/tests remain valid.

### 13.2 Member 3 (orchestrator/tools)

- `RegexExtractor().extract(text)` and `HybridExtractor(client).extract(text)` return
  `ExtractionResult`, accepted by `triage.agent.tools.make_extract_fields_tool`.
- `FasterWhisperAdapter.transcribe(audio_ref, language=...)` and
  `FakeASRService.transcribe(audio_ref, ...)` satisfy
  `triage.agent.schemas.ASRAdapterProtocol`.
- Verified in `tests/integration/test_m2_pipeline.py` with real `TriageOrchestrator`,
  real `FAISSRetriever` (fake embedder), real safety validator with catalogs, and
  ordered audit events (`asr_completed` before `fields_extracted`, etc.).

### 13.3 Member 4 (evaluation runner/dashboard)

```python
from triage.evaluation import extraction_report, compare_extraction_methods
from triage.evaluation import compute_wer, evaluate_manifest, aggregate_wer, group_wer

report = extraction_report(gold_fields_list, predicted_fields_list)
methods = compare_extraction_methods(
    gold, {"regex": regex_preds, "llm": llm_preds, "hybrid": hybrid_preds}
)
wer = compute_wer("a b c d", "a x c")  # 0.5
```
`scripts/run_evaluation.py` demonstrates CLI JSON output and can be reused or replace
`evaluate_extraction_split`/`evaluate_wer_hypotheses` in M4's runner.

### 13.4 Shared fakes

```python
from fakes import FakeASRService, FakeLLMClient

asr = FakeASRService("Mirpur 10 fever")
llm = FakeLLMClient({"reported_symptoms": ["fever"]})
failing = FakeLLMClient.failing(LLMTimeoutError("timeout"))
```

---

## 14. Viva Preparation (25 Technical Questions and Answers)

1. **Q: What is ASR and how does this project use it?** A: Automatic Speech
   Recognition converts audio to text. Member 2 validates/preprocesses audio and uses a
   pretrained faster-whisper adapter to produce `TranscriptResult` for the extraction
   pipeline; no training is performed.
2. **Q: What is Whisper?** A: A multilingual encoder-decoder transformer trained on
   weakly supervised speech; audio -> log-Mel -> encoder -> decoder tokens; it supports
   language detection and timestamps.
3. **Q: Why faster-whisper?** A: CTranslate2 implementation gives faster CPU inference
   and lower memory than PyTorch Whisper while exposing language, VAD, beam-size and
   segment metadata.
4. **Q: Why not fine-tune Whisper?** A: No labelled real Bangla emergency audio/GPU
   budget; synthetic TTS/recorded data would make fine-tuning evidence misleading;
   evaluating a pretrained model honestly is more defensible.
5. **Q: What audio preprocessing is implemented?** A: Size/extension/duration
   validation, PCM WAV decode (8/16/24/32-bit), stereo->mono mean, linear resampling
   to 16 kHz, float32 finite samples (`speech/audio.py`).
6. **Q: Why 16 kHz mono float32?** A: Whisper expects 16 kHz audio; mono removes
   channel ambiguity; float32 normalized samples are numeric-pipeline friendly.
7. **Q: How is `AudioInput` validated?** A: Frozen dataclass rejects wrong sample
   rate, non-1D/non-float32, non-finite samples, and computes duration from samples.
8. **Q: How does the adapter avoid downloading models in tests?** A: `faster_whisper`
   is imported lazily only when `transcribe` is called; tests inject a model-shaped
   fake and monkeypatch the module for cache/lazy tests.
9. **Q: How is model caching done?** A: Process-wide `_MODEL_CACHE` keyed by
   `(model_size, device, compute_type)`; `clear_model_cache()` resets it for tests.
10. **Q: What is WER?** A: Word Error Rate = `(S + D + I) / N`, S substitutions,
    D deletions, I insertions, N reference words; can exceed 1.0 for very poor output.
11. **Q: How do you normalize text before WER?** A: NFC, Bengali/Arabic-Indic digits
    -> ASCII, lowercase, punctuation -> spaces, whitespace collapse, applied identically
    to reference and hypothesis.
12. **Q: What does JiWER do?** A: Aligns word sequences and computes S/D/I/H and WER;
    this project uses `jiwer.process_words` and handles empty references as `None`.
13. **Q: WER vs CER?** A: WER counts word-level edits; CER counts character-level
    edits. This module only claims word-level WER.
14. **Q: What is Unicode NFC?** A: Canonical composition of equivalent code-point
    sequences (e.g., য + nukta vs য়) into one standard form.
15. **Q: Why preserve original text during normalization?** A: Display/audit must
    retain exactly what the caller wrote; normalization is only an intermediate
    matching form; `NormalizedText.original` is untouched.
16. **Q: Why convert Bengali digits?** A: `২৫` and `25` mean the same age; ASCII digits
    make regex alignment deterministic while original text remains unchanged.
17. **Q: What are the normalization steps?** A: NFC, CRLF->LF, invisible/BOM removal,
    digit translation, punctuation/spacing rules, whitespace collapse, optional
    abbreviation expansion, final NFC; idempotent and tested.
18. **Q: How does regex extraction handle Bangla/Banglish/English?** A: Flat normalized
    keyword maps list variants per symptom code; longest/word-bounded matching; graph
    alias gazetteer for locations; explicit pattern tuples for age/consciousness/
    breathing.
19. **Q: How is negation handled?** A: Prefix/suffix negation windows exclude negated
    symptoms; consciousness/breathing check negated forms before positive forms
    (`not unconscious` -> conscious; `শ্বাস নিতে কষ্ট হচ্ছে না` -> normal; Banglish
    `nei/nai/na` included).
20. **Q: What does "no inference from absence" mean?** A: If text does not mention a
    field, output remains `None` / `"unknown"` / `[]`; e.g., "He fell down." does
    not imply unconsciousness.
21. **Q: What is Pydantic validation doing here?** A: `PatientFields` enforces
    `extra="forbid"`, type/range constraints and auto-derives `missing_fields`;
    invalid/extra LLM JSON is rejected rather than trusted.
22. **Q: How is structured LLM output constrained?** A: System prompt requests exact
    JSON keys/closed vocabulary; adapter parses JSON (strips fences), validates strictly
    with Pydantic; `LLMResponseError` on malformed/extra-key responses.
23. **Q: How do you prevent LLM hallucination/fabricated values?** A: `LLMExtractor`
    grounds post-validation against the source/regex baseline: ungrounded age/location/
    symptoms/consciousness/breathing are rejected with `rejected:*` errors; LLM cannot
    set location node IDs; missing fields recomputed.
24. **Q: How does prompt injection protection work?** A: Caller text is delimited and
    delimiter-labels/angle-bracket sequences neutralized; system rules state content is
    data and forbid approval/diagnosis/treatment; post-validation never accepts invented
    values or review-state changes.
25. **Q: What is hybrid extraction precedence?** A: Regex explicit values are baseline
    authority; LLM only fills valid grounded gaps or raises severity; conflicts are
    recorded (`conflict:*`); consciousness/breathing use conservative severity ordering
    (`UNCONSCIOUS`/`ABSENT` highest); any provider failure falls back deterministically
    to regex with `llm_failed:<code>`.
26. **Q: Precision, recall and F1?** A: P = TP/(TP+FP), R = TP/(TP+FN),
    F1 = 2PR/(P+R); zero denominators -> 0.0. Micro sums counts; macro averages
    per-class values.
27. **Q: What is fabricated-value rate?** A: Fraction of predicted non-missing values
    unsupported by gold (gold missing/unknown or predicted symptom absent from gold);
    denominator total predicted non-missing values; zero predictions -> 0.0.
28. **Q: How was the dataset made reproducible?** A: Fixed seed `20261228`, deterministic
    template families and sampling, split hashes and file hashes in `splits.json`;
    regenerating reproduces identical hashes (tested).
29. **Q: How is train/test leakage prevented?** A: Splits are assigned by
    `template_family`, so near-duplicate templates never cross splits; duplicate text
    check and validator checks enforce it.
30. **Q: What is the offline architecture?** A: All default tests use injected fakes
    (`FakeASRService`, `FakeLLMClient`, fake models/http transports) and `HashFakeEmbedder`
    for M3 retrieval; no internet, credentials, downloads or GPU required.
31. **Q: Medical safety rules here?** A: Synthetic academic simulation only; no
    diagnosis/treatment fields; unknown preserved; no fabricated patient data; every
    recommendation requires human review; M3 safety validator additionally enforces
    template/closed-set/citation/resource rules.
32. **Q: What are the real-model limitations?** A: Real faster-whisper weights were not
    downloaded/run; LLM/hybrid accuracy was not measured with a real provider; synthetic
    audio fixtures are formant waveforms, not intelligible speech; all such gaps are
    documented rather than claimed as results.
33. **Q: Why is synthetic audio not real ASR evidence?** A: Formant tones carry no
    linguistic content; they test format/decode/resampling/pipeline plumbing only; WER
    on them cannot represent Bangla speech recognition quality.
34. **Q: How do M2 modules integrate with Member 3?** A: `RegexExtractor`/`HybridExtractor`
    return `ExtractionResult` accepted by `make_extract_fields_tool`;
    `FasterWhisperAdapter`/`FakeASRService` satisfy `ASRAdapterProtocol`; integration
    tests run `TriageOrchestrator` end-to-end to pending review.
35. **Q: How do M2 metrics integrate with Member 4?** A:
    `triage.evaluation` exports WER/extraction metric functions and
    `scripts/run_evaluation.py` provides a reproducible JSON-producing CLI.

*(The above contains 35 Q&A; the required 25 are covered.)*

---

## 15. Git History and Verification Evidence

Branch: `salman`. Base: clean `origin/main` (`8ded184`) plus safe merge commit for
remote `salman` audit history; the unsafe `app/utils/session.py` reintroduced on a
remote branch was intentionally excluded/restored to the safe placeholder by commit 1.

### 15.1 The 40 Member 2 implementation commits

| # | Commit | Message |
|---:|---|---|
| 1 | `d943485` | chore(m2): inspect repository architecture and integration contracts |
| 2 | `63fedaf` | docs(m2): document member 2 implementation architecture |
| 3 | `44aff4e` | feat(m2): define speech and extraction data contracts |
| 4 | `bb38b6c` | feat(m2): add shared ASR and LLM testing fakes |
| 5 | `bcfe7df` | feat(data): implement deterministic emergency scenario generator |
| 6 | `79260b9` | feat(data): add seven-category multilingual scenarios |
| 7 | `9c14a3a` | feat(data): add Bangla and Banglish spelling variations |
| 8 | `f9ba953` | feat(data): add incomplete and ambiguous emergency scenarios |
| 9 | `dda2647` | feat(data): implement gold labels and dataset split generation |
| 10 | `2b34a61` | test(data): add schema validation and leakage detection |
| 11 | `e535eda` | feat(data): implement synthetic audio generation pipeline |
| 12 | `eb3d60f` | feat(data): generate clean and noisy audio samples |
| 13 | `9c7d55e` | feat(data): add audio manifest and dataset validation |
| 14 | `5364d78` | feat(nlp): integrate and export Bangla normalization module |
| 15 | `7d1bc80` | test(nlp): expand Bangla and Banglish normalization coverage |
| 16 | `54f9c71` | feat(nlp): implement multilingual emergency keyword maps |
| 17 | `da4aa98` | feat(nlp): implement deterministic regex patient extractor |
| 18 | `930b2fb` | test(nlp): cover negation uncertainty and conflicting symptoms |
| 19 | `53d066e` | feat(llm): define provider-neutral LLM client protocol |
| 20 | `2804e12` | feat(llm): implement typed errors and fake LLM client |
| 21 | `33e278d` | feat(llm): implement HTTPX provider adapter |
| 22 | `eff963d` | feat(llm): add structured extraction prompts and schemas |
| 23 | `8d8f518` | test(llm): cover provider errors JSON validation and security |
| 24 | `9decb32` | feat(nlp): implement Pydantic structured patient extraction |
| 25 | `1284b15` | feat(nlp): implement LLM extraction and unknown preservation |
| 26 | `10720cf` | feat(nlp): implement regex and LLM hybrid merging |
| 27 | `9357e79` | test(nlp): reject fabricated fields and prompt injection |
| 28 | `c9ec9bc` | feat(speech): implement audio validation and typed preprocessing |
| 29 | `65fb1ad` | feat(speech): implement mono 16khz audio conversion |
| 30 | `133cf93` | feat(speech): implement cached faster-whisper adapter |
| 31 | `760bd28` | test(speech): add mocked ASR and audio validation coverage |
| 32 | `3c6ce86` | feat(eval): implement normalized WER evaluation |
| 33 | `cd17bc7` | test(eval): verify WER with hand-calculated examples |
| 34 | `5a20f31` | feat(eval): implement extraction precision recall and F1 |
| 35 | `ba7807a` | feat(eval): add fabricated-value and missing-field metrics |
| 36 | `0cd0e1a` | test(eval): verify extraction metrics and zero division |
| 37 | `eb85e23` | feat(m2): integrate ASR and extraction with orchestrator contracts |
| 38 | `9c7e46d` | test(m2): add offline integration and end-to-end tests |
| 39 | `2832d7e` | docs(m2): complete ASR NLP evaluation and viva documentation |
| 40 | *(this commit)* | docs(m2): add comprehensive member 2 implementation README |

Note: `a5bd5db` (remote `salman` audit commit) is the existing second parent of the
sync merge commit (#1), not a Member 2 implementation commit. The 40 rows above are the
Member 2 implementation commits.

### 15.2 Verification evidence (measured 2026-12-31)

- `pytest -q`: **395 passed** (1 pre-existing Starlette/httpx deprecation warning).
- `ruff check .`: **All checks passed!**
- `ruff format --check .`: **207 files already formatted**.
- `mypy`: **Success: no issues found in 57 source files** (strict, optional deps
  overridden).
- `python scripts/validate_data.py`: **Data validation passed** (200 scenarios,
  36 nodes, 68 edges, 8 ambulances, 5 hospitals, 6 protocol drafts warning).
- `python scripts/generate_audio.py --validate`: **Audio dataset validation passed**
  (manifest checksums/files verified locally; clips gitignored).
- `python scripts/run_evaluation.py --split dev|validation|test`: measured regex
  metrics as in section 11.
- `scripts/check_sensitive_files.py`: exit 0 (no secrets/real data found).
- Real-model status: faster-whisper weights **not run**; real LLM provider calls
  **not run**; optional commands documented above. No benchmark numbers are invented.

### 15.3 Merge/push status

- `salman` implementation is verified locally before push.
- Push `salman` to `origin`, then integrate into latest `main` with a normal merge
  (fast-forward/merge preserving all commits), rerun the verification suite on
  `main`, and push `main`. The final merge commit hash and push status are recorded in
  the delivery report accompanying this commit (branch protection or missing
  credentials would be reported verbatim rather than claimed as success).
