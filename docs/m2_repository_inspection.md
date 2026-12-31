# Member 2 Repository Inspection and Architecture Report

Date: 2026-12-28
Branch: `salman`
Author: Member 2 implementation pass

## 1. Repository State at Inspection

- Remote `origin/main` was `8ded184` (merge of audit branch into `main`).
- Local `salman` was synchronized to clean `origin/main` history (`8ded184`) before
  Member 2 implementation.
- `origin/salman` was a diverged copy (`a5bd5db`) that reintroduced unsafe
  `app/app.py` / `app/utils/session.py` changes (network fetch + downloaded JavaScript
  execution). Those changes were **not** accepted: the merge resolution restores the
  documented safe placeholder versions from `aee8eec` and preserves the audit report
  files.
- `origin/feat/nlp-normalization` (`13b64af`) contains the existing normalization
  module and tests (also with the unsafe app changes). Only the normalization source
  and tests are integrated into this implementation.
- `origin/feat/routing-fixtures` (`991a88c`) contains synthetic graph fixtures plus
  the same unsafe app changes; fixtures are already present on `main`.
- `origin/joy` is a duplicate of Member 3's merged history.

## 2. Authoritative Contracts Found

- `src/triage/core/models.py`: `PatientFields`, `ExtractionResult`, `TranscriptResult`,
  `TranscriptSegment`, `RetrievedChunk`, `RouteResult`, `RecommendationDraft`,
  `SafetyResult`, `AuditEvent`, `OrchestrationResult`.
- `src/triage/core/enums.py`: `Consciousness`, `Breathing`, `ExtractionMethod`,
  `InputType`, `CaseStatus`, and others.
- `src/triage/config/settings.py`: `Settings` with `whisper_model_size`, `llm_provider`,
  `llm_model`, `llm_api_key`, `max_upload_mb`, `max_audio_seconds`, `top_k`, etc.
- `src/triage/agent/schemas.py`: `ASRAdapterProtocol` expects
  `transcribe(audio_ref: str, *, language="bn")`; `ExtractorProtocol` accepts
  `ExtractionResult | PatientFields`; `LLMClientProtocol` uses keyword-only
  `complete_json(system, user, schema)`.
- `src/triage/agent/orchestrator.py`: `TriageOrchestrator` consumes injected ASR,
  extractor, retriever, M4 services, and repositories.
- `docs/INTERFACE_AGREEMENT.md`, `docs/09_ASR_IMPLEMENTATION.md`,
  `docs/10_NLP_EXTRACTION.md`, `docs/22_TEAM_MEMBER_2_GUIDE.md`.

## 3. Member 2 Implementation Decisions

1. Reuse `core` models directly; do not redefine `PatientFields`, `ExtractionResult`,
   or `TranscriptResult`.
2. Implement `AudioInput` in `speech/audio.py` and support both the agreement's
   `AudioInput` object and the M3/M1 `audio_ref` path string in the whisper adapter.
3. Keep all model/provider loading lazy and injectable so default tests remain offline.
4. Preserve the existing normalization implementation (`normalize.py` + its 19 tests).
5. Use deterministic synthetic data with fixed seeds and family-level split isolation.
6. Provide deterministic fakes in `tests/fakes.py` for ASR and LLM while leaving
   existing `FakeOrchestrator`/`TestBackend` behavior intact.

## 4. Safety and Security Notes

- The unsafe `app/utils/session.py` version found on remote `salman` and feature
  branches is intentionally excluded from the working tree. The safe placeholder
  documented in `docs/project-status.md` is restored.
- No API credentials or model weights are committed; audio binaries and index artifacts
  remain gitignored.
