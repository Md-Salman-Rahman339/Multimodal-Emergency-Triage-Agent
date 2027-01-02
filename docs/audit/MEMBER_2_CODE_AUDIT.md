# Member 2 Code Audit - Speech Recognition, NLP and Patient Information Extraction

Audit date: 2026-12-28
Auditor: Senior engineering audit (offline repository inspection + test execution)
Repository: `https://github.com/Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent.git`

## 1. Scope and Inspected Evidence

- `origin/main` = `aee8eec` (checked out locally by fast-forwarding `main`; working tree clean).
- `origin/salman` = `9322aa7` (18 commits behind `origin/main`; contains Member 1 work only).
- Member 2 branch: `origin/feat/nlp-normalization` = `91a584a`
  - Parent: `aee8eec` (one commit ahead of `origin/main`).
  - Author: MostakimKhanDS `<khanmostakim981@gmail.com>`, 2026-12-28.
  - Commit: `feat(nlp): add Bangla and Banglish text normalization`.
  - Files changed compared with `origin/main`: only
    `src/triage/nlp/normalize.py` (+201) and `tests/unit/test_bangla_normalize.py` (+245).
  - Not merged into `main` or `salman`; no pull request merge commit exists for it.
- No other Member 2 commits exist on any remote branch (`git log --all --author=Mostakim` returns
  one commit).
- Files on `origin/main` checked for absence of Member 2 deliverables:
  - `src/triage/speech/__init__.py` -> placeholder `# TODO(owner)`.
  - `src/triage/nlp/__init__.py` -> placeholder `# TODO(owner)`.
  - `src/triage/llm/__init__.py` -> placeholder `# TODO(owner)`.
  - No `speech/audio.py`, `speech/whisper_adapter.py`, `nlp/regex_extractor.py`,
    `nlp/extractor.py`, `llm/client.py`, `llm/provider_factory.py`, `llm/prompts.py`.
  - No `src/triage/evaluation/asr_metrics.py` or `extraction_metrics.py` on `main` or on
    `feat/nlp-normalization`.
  - `data/scenarios/README.md` only (one line); no `data/scenarios/text/*.jsonl`,
    no `data/scenarios/splits.json`, no `REVIEW.md`.
  - `data/audio/` contains only `.gitkeep`; no `manifest.jsonl` and no audio clips.
  - `scripts/generate_scenarios.py` is a TODO stub; `scripts/run_evaluation.py` is a TODO stub.
  - `tests/fakes.py` contains only `FakeOrchestrator` and `TestBackend`; no
    `FakeASRService` or `FakeLLMClient`.
  - No `tests/unit/test_asr.py`, `test_extraction.py`, `tests/evaluation/test_asr_metrics.py`,
    `test_extraction_metrics.py`.
- `docs/09_ASR_IMPLEMENTATION.md` and `docs/10_NLP_EXTRACTION.md` were not updated by Member 2;
  both still state full-system status `Planned` (last touched by documentation commits).
- No hard-coded secrets or credentials observed in Member 2 code or branch.

## 2. Task-by-Task Audit (M2-01 to M2-13)

Status legend: PASS = implemented and verified; PARTIAL = some requirements implemented with
important gaps; FAIL = missing/incorrect/unusable; NOT VERIFIED = insufficient evidence;
BLOCKED = external dependency unavailable.

| Task ID | Requirement | Evidence / file | Test evidence | Status | Severity | Required correction |
|---|---|---|---|---|---|---|
| M2-01 | ~200 synthetic text scenarios, 7 categories, Bangla/Banglish/English, spelling/incomplete variants, gold labels, reproducibility, splits, no leakage, JSONL schema, human review | `data/scenarios/README.md` only; `scripts/generate_scenarios.py` is TODO; no scenario files | `scripts/validate_data.py` fails: `scenarios/text: missing required directory` | FAIL | Critical | Implement deterministic generator + 200 labelled scenarios + splits + review notes; validate with `validate_data.py` |
| M2-02 | 30-50 synthetic audio clips, manifest, gold transcripts, language/audio metadata, clean/noisy, reproducible, valid format (16 kHz mono), gitignored audio, no real PII | `data/audio/.gitkeep` only; no manifest, no clips, no generator | None; no audio loader tests | FAIL | Critical | Implement audio synthesis/generation and manifest; store audio outside Git (only manifest + generation params tracked) |
| M2-03 | Bangla normalization: Unicode, digits, punctuation, whitespace, variants, original preserved, deterministic, tests; must not destroy negation/symptom meaning | `origin/feat/nlp-normalization:src/triage/nlp/normalize.py` | `tests/unit/test_bangla_normalize.py`: 19 passed in branch worktree; `ruff check` and `ruff format --check` passed on branch | PASS (unmerged) | High (integration only) | Merge branch into `main`/`salman`; export from `nlp/__init__.py`; update `docs/10`; note limitation that only 5 ASCII abbreviations are expanded (no Banglish spelling-variant map) |
| M2-04 | Regex baseline extractor: keyword maps (Bangla/Banglish/English), consciousness/breathing/age/location/aliases, negation/conflicts/missing/unknown, extraction metadata | No `nlp/regex_extractor.py`; `nlp/__init__.py` placeholder | None | FAIL | Critical | Implement full deterministic extractor per `docs/10_NLP_EXTRACTION.md` section 4 and tests below |
| M2-05 | Provider-neutral `LLMClient` protocol + fake | No `src/triage/llm/` implementation; no `FakeLLMClient` in `tests/fakes.py` | None | FAIL | Critical | Add `LLMClient` protocol, `LLMError`, deterministic fake, and tests |
| M2-06 | Provider adapter + prompts via HTTPX, timeouts, errors, key protection, JSON/Pydantic validation, extra-key rejection, retry, config | `src/triage/llm/__init__.py` placeholder; `scripts`/docs note adapter missing; M3 readiness check explicitly reports it absent | None | FAIL | Critical | Implement HTTPX OpenAI-compatible adapter, settings wiring, prompts, JSON schema validation, typed errors, retry/timeout tests with mocked transport |
| M2-07 | Structured extractor + hybrid logic: `PatientFields`, raw response, method, validation errors, missing fields, unknown preservation, precedence, conflicts, hallucination rejection, injection resistance | No `nlp/extractor.py` | None | FAIL | Critical | Implement LLM extractor + hybrid merge + fabricated-value rejection + injection-safe prompts; tests listed below |
| M2-08 | Audio validation/preprocessing: size/duration/type checks, decode, mono, 16 kHz, float32, typed errors | No `speech/audio.py` | None | FAIL | High | Implement audio preprocessing and `AudioInput` contract; tests with generated WAV |
| M2-09 | faster-whisper adapter: lazy cached model, language, empty/error handling, timing/metadata, fake model tests, real model optional | No `speech/whisper_adapter.py` | None | FAIL | Critical | Implement `FasterWhisperAdapter` (lazy/cached, configurable model, typed failures) and fake model tests |
| M2-10 | WER metrics with JiWER: normalization policy, per-clip, aggregate, condition grouping, empty-reference handling, hand-calculated tests | No `src/triage/evaluation/asr_metrics.py`; `jiwer` only declared in optional `eval` deps | None | FAIL | High | Implement normalized WER metrics and hand-calculated fixtures |
| M2-11 | Extraction metrics: per-field P/R/F1, missing-field accuracy, null handling, fabricated-value rate, exact match, zero-division | No `src/triage/evaluation/extraction_metrics.py` | None | FAIL | High | Implement metrics with aligned predictions/gold labels and fabricated-value rate |
| M2-12 | Error analysis + docs: ASR/Bangla/Banglish limitations, extraction failure categories, measured metrics, dataset config, reproducible instructions, actual results only | `docs/09` and `docs/10` still say `Planned`; no error analysis; no measured results | None | FAIL | High | After M2-01..11, run reproducible evaluation and update docs with measured values only |
| M2-13 | Integration/viva support: M1 contracts, M3 agent, M4 evaluation, fakes, imports, deps, integration tests, docs | Only unmerged normalization; no shared fakes; no ASR/extractor/LLM adapter to wire into M3 orchestrator or M4 runner | M3 orchestrator tests use local fakes only; no real M2 adapter integration | FAIL | High | Merge M2-03; deliver shared fakes and adapters; add integration test with `TriageOrchestrator`; update docs/viva notes |

## 3. Detailed Findings

### 3.1 Verified strength: M2-03 normalization is solid within its scope

The single delivered module is deterministic and well tested:

- NFC normalization, CRLF/CR->LF, invisible character removal, Bengali/Arabic-Indic/Extended
  Arabic-Indic digit to ASCII, punctuation variants (danda, quotes, dashes, ellipsis), repeated
  mark collapse, whitespace collapse, optional controlled abbreviation expansion, final NFC.
- Original input is preserved in frozen `NormalizedText.original`.
- Negation/uncertainty words are not removed (`test_negation_and_uncertainty_words_unchanged`).
- Idempotence is tested; location aliases from `data/graph/location_aliases.json` do not collide
  after `normalize_for_matching`.
- 19/19 tests pass in an isolated worktree of `origin/feat/nlp-normalization`; Ruff passes.
- Limitations to document: only `y/o`, `yr`, `yrs`, `hosp`, `amb` abbreviations are expanded;
  no Banglish spelling-variant canonicalization (e.g. `byatha`/`betha`), which is acceptable only
  if the regex/LLM keyword maps cover variants. The branch is not merged and `nlp/__init__.py`
  still does not export it.

### 3.2 Critical gap: no extraction stack (M2-04, M2-05..07)

No Member 2 file exists for the regex extractor, LLM protocol/client, prompts, structured
extractor, hybrid merge, or fabricated-value rejection. This means:

- The system cannot turn Bangla/Banglish/English text into `PatientFields` using M2 code.
- M3's `TriageOrchestrator` requires an injected `ExtractorProtocol`; only test fakes exist.
- M3's RAG-vs-LLM experiment (`M3-12`) is blocked because it requires Member 2's
  `src/triage/llm/` adapter and configured provider settings.
- M4's evaluation runner cannot compare regex vs LLM vs hybrid.
- The required prompt-injection defenses, extra-key rejection, and unknown-preservation
  guarantees for LLM extraction are absent.

Required behavioural checks that currently have no implementation (from the brief):
`He fell down.` (must stay unknown, not unconscious), `He is unconscious.`, `He is not
unconscious.`, `বাবার বয়স জানা নেই।` (age unknown), `শ্বাস নিতে কষ্ট হচ্ছে না।` (negated
breathing difficulty must not become `difficult`/`absent`).

### 3.3 Critical gap: no ASR stack or audio dataset (M2-02, M2-08, M2-09)

`data/audio` is empty, there is no manifest, no audio preprocessing, and no faster-whisper adapter.
The M3 orchestrator audio path (`transcribe_audio`) has only fake adapters in tests. The API
audio endpoint stores a temporary file and deletes it after orchestration; without M2's decoder
and adapter it cannot produce a transcript. No real-model resource plan/documentation exists.

### 3.4 Missing evaluation metrics and evidence (M2-10..12)

Neither `asr_metrics.py` nor `extraction_metrics.py` exists. `jiwer` and `scikit-learn` are
declared in optional dependencies, but no code imports them. There are no measured scores,
no error analysis, and the two implementation guides still report `Planned`.

### 3.5 Process/integration issue

`feat/nlp-normalization` is one commit ahead of `origin/main`, while the `salman` branch is far
behind `origin/main` and contains none of Member 2's or Member 3's work. The request's premise
that "all branch work will be in salman" is incorrect for this repository state.

## 4. Completion Score

Method: 13 subtasks from `docs/22_TEAM_MEMBER_2_GUIDE.md`; status weights PASS=1.0, PARTIAL=0.5,
BLOCKED=0.25, FAIL=0, NOT VERIFIED=0. Completion = sum(weights)/13.

- M2-03 = PASS (1.0); all other 12 subtasks = FAIL (0.0).
- Task-count completion: **1/13 = 7.7%** (only 1 fully verified task).
- Hours-weighted estimate using guide effort midpoints: delivered M2-03 = 7 of 96 planned hours
  = **~7.3%**. Remaining estimated effort ~89 hours.

## 5. Verification Boundary

- Verified: M2-03 normalization tests (19), Ruff on its branch.
- Not verified / absent: every other M2 deliverable, because the files do not exist.
- Environment: Python 3.12.7 venv; installed `numpy` and `faiss-cpu` only to run the existing
  offline suite for the audit. No model downloads or paid APIs were used.
