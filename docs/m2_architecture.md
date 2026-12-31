# Member 2 Implementation Architecture

This document describes the architecture implemented by Member 2 for speech
recognition, Bangla/Banglish NLP, patient information extraction, provider-neutral
LLM integration and evaluation.

## Module Boundaries

```mermaid
flowchart LR
    A[Audio bytes / audio_ref] --> B[speech.audio\nvalidate + decode]
    B --> C[AudioInput\nmono float32 16 kHz]
    C --> D[speech.whisper_adapter\ncached faster-whisper]
    D --> E[TranscriptResult]
    E --> F[nlp.normalize\nNFC + digits + punctuation]
    T[Raw text] --> F
    F --> G[nlp.regex_extractor\nkeyword maps + negation]
    F --> H[nlp.extractor\nLLM extraction + grounding]
    G --> I[Hybrid merge\nprecedence + conflict flags]
    H --> I
    I --> J[PatientFields / ExtractionResult]
    J --> K[Member 3 orchestrator]
    J --> L[Member 4 evaluation]
    M[llm.client protocol] --> H
    N[llm.provider_factory HTTPX] --> M
    O[evaluation.asr_metrics] --> L
    P[evaluation.extraction_metrics] --> L
```

## Responsibilities

- **Speech** owns audio validation, typed limits, WAV decoding, mono/16 kHz
  conversion, lazy faster-whisper model loading and `TranscriptResult` creation.
- **NLP** owns deterministic normalization, regex keyword extraction, LLM structured
  extraction, hybrid merging, unknown preservation and missing-field derivation.
- **LLM** owns the provider-neutral client protocol, typed errors, prompt templates,
  JSON parsing, Pydantic validation and the HTTPX OpenAI-compatible adapter.
- **Evaluation** owns normalized WER and extraction precision/recall/F1, exact-match,
  missing-field accuracy and fabricated-value metrics.

## Integration Contracts

- All domain data uses Member 1's `triage.core.models` contracts; no parallel
  `PatientFields`, `ExtractionResult` or `TranscriptResult` definitions are created.
- `Extractor.extract(text)` returns `ExtractionResult` accepted by
  `triage.agent.tools.make_extract_fields_tool`.
- `FasterWhisperAdapter.transcribe` accepts either `AudioInput` or an `audio_ref`
  path string so it satisfies the agreement and Member 3's `ASRAdapterProtocol`.
- `LLMClient.complete_json(*, system, user, schema)` matches the shared protocol.
- Offline default tests use injected fakes; real models/providers are optional.

## Safety Properties

- Missing values remain `None` / `"unknown"` / `[]`; nothing is inferred from absence.
- Negation is checked before positive keyword matching.
- LLM proposals are grounded against the source text before being accepted.
- Prompt injection text is delimited and treated as untrusted data.
- The extractor never emits diagnosis or treatment fields.
