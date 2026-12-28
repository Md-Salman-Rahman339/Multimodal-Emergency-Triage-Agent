# Critical and Major Defects - Register with Correction Specification

Audit date: 2026-12-28
This register contains every defect that prevents Member 2/3 work from satisfying the project
requirements. Severity: Critical = blocks core function or breaks a safety invariant; High =
blocks integration/deliverable; Medium = quality or partial requirement; Low = documentation.

---

## DEF-M2-001 - Text scenario dataset and split missing

1. **Defect ID:** DEF-M2-001
2. **Affected member:** Member 2
3. **Affected subtask:** M2-01
4. **File/function:** `data/scenarios/text/*.jsonl`, `data/scenarios/splits.json`,
   `data/scenarios/REVIEW.md`, `scripts/generate_scenarios.py:generate` (not implemented)
5. **Current behavior:** Only `data/scenarios/README.md` exists; `validate_data.py` fails with
   `scenarios/text: missing required directory`.
6. **Expected behavior:** ~200 synthetic scenarios across 7 emergency categories in
   Bangla/Banglish/English, with spelling variants, incomplete/ambiguous cases, gold `PatientFields`
   labels, seed-reproducible JSONL, train/dev/test split with leakage check, and human review notes.
7. **Why wrong:** Provides no data for extraction/metrics/comparison; blocks M2-04, M2-10..12,
   M4 evaluation and `validate_data.py`.
8. **Technical explanation:** A deterministic generator must combine category templates with
   combinatorial field values and controlled perturbations, associate gold labels, and split by
   scenario "family" or hash to prevent near-duplicate leakage. Gold labels must obey
   `PatientFields` (including derived `missing_fields`) and closed symptom codes.
9. **Exact correction:** Implement a seeded generator (`random.Random(SEED)` / NumPy Generator),
   emit JSONL with schema documented in `docs/08_DATASET_DESIGN.md`, write split manifest with
   hashes, add `REVIEW.md` describing sampling and reviewer sign-off state, and run
   `scripts/validate_data.py`.
10. **Suggested code structure:**
    ```text
    scripts/generate_scenarios.py   # CATEGORIES, TEMPLATES, VARIANTS, render(), gold labels, split
    data/scenarios/text/train.jsonl
    data/scenarios/text/dev.jsonl
    data/scenarios/text/test.jsonl
    data/scenarios/splits.json      # seed, counts, sha256 per split, leakage summary
    data/scenarios/REVIEW.md
    tests/unit/test_scenarios_dataset.py
    ```
11. **Tests required:** schema validation; 7 categories each covered; 3 language variants;
    fixed-seed byte-identical output; split counts; normalized-text duplicate leakage = 0; gold
    labels validate; incomplete cases contain expected missing fields; validate_data passes.
12. **Acceptance criteria:** Deterministic rerun produces identical files; 180-220 scenarios;
    all 7 categories >= 10; validate_data exit 0; review notes present.
13. **Dependencies:** M1 contracts, `scripts/validate_data.py`, `docs/08`.
14. **Estimated correction time:** 10-14 h.

---

## DEF-M2-002 - Regex baseline extractor missing

1. **Defect ID:** DEF-M2-002
2. **Affected member:** Member 2
3. **Affected subtask:** M2-04
4. **File/function:** `src/triage/nlp/regex_extractor.py:extract` (missing)
5. **Current behavior:** No file; `nlp/__init__.py` is a TODO placeholder; no symptom/age/
   consciousness/breathing/location matching exists outside the Stage-1 `visual-mvp` demo.
6. **Expected behavior:** Deterministic extractor returning `ExtractionResult` with
   `PatientFields(extraction_method="regex")`: keyword maps in Bangla/Banglish/English, age
   digits+unit, location gazetteer aliases to graph nodes, explicit consciousness/breathing,
   negation handling, conflict detection, missing/unknown preservation.
7. **Why wrong:** Core deliverable; without it the system cannot extract fields offline, hybrid
   mode cannot be built, and baseline metrics cannot be produced.
8. **Technical explanation:** Normalize via M2-03 `normalize_for_matching`. Apply longest-phrase
   keyword maps on clause boundaries. Distinguish absence from negation (e.g. `বুকে ব্যথা নেই`
   must not set `chest_pain`; `not unconscious` must not set `unconscious`; `শ্বাস নিতে কষ্ট হচ্ছে
   না` must not set `difficult`/`absent`). `fell down` alone must leave consciousness unknown.
   Severity precedence for explicit conflicting statements: retain conservative/severe value and
   add a conflict flag for review; never infer missing from absence.
9. **Exact correction:** Implement `regex_extractor.py` plus exported keyword tables and helpers;
   wire `nlp/__init__.py`; add tests for all examples and conflict/negation cases.
10. **Suggested code structure:**
    ```text
    src/triage/nlp/regex_extractor.py
        SYMPTOM_PATTERNS, CONSCIOUSNESS_PATTERNS, BREATHING_PATTERNS, AGE_PATTERNS
        load_location_aliases(path) -> dict[str, str]
        extract_fields(text) -> ExtractionResult
    src/triage/nlp/__init__.py   # exports normalize, extract_fields
    tests/unit/test_extraction.py
    ```
11. **Tests required:** `He fell down.` -> consciousness UNKNOWN; `He is unconscious.` ->
    UNCONSCIOUS; `He is not unconscious.` -> not UNCONSCIOUS; `বাবার বয়স জানা নেই।` -> age None;
    `শ্বাস নিতে কষ্ট হচ্ছে না।` -> not DIFFICULT/ABSENT; `বুকে ব্যথা নেই` -> no chest_pain; Bangla/
    Banglish/English symptom variants; location alias (`মিরপুর ১০`, `Mirpur-10` -> `mirpur_10`);
    unknown values; missing_fields derived; conflicting explicit statements flag review.
12. **Acceptance criteria:** All tests pass; no fabricated values; output validates against
    `PatientFields`; extractor is fully offline and deterministic.
13. **Dependencies:** M2-03 merge, `data/graph/location_aliases.json` (exists), M1 contracts.
14. **Estimated correction time:** 10-16 h.

---

## DEF-M2-003 - LLM client, provider adapter, structured/hybrid extractor missing

1. **Defect ID:** DEF-M2-003
2. **Affected member:** Member 2
3. **Affected subtasks:** M2-05, M2-06, M2-07
4. **File/function:** `src/triage/llm/{client.py,provider_factory.py,prompts.py}`,
   `src/triage/nlp/extractor.py` (all missing); `src/triage/llm/__init__.py` placeholder.
5. **Current behavior:** No `LLMClient` protocol/adapter, no prompts, no Pydantic structured
   extraction, no hybrid merge or hallucination rejection; `FakeLLMClient` absent from
   `tests/fakes.py`. M3's experiment readiness reports adapter missing.
6. **Expected behavior:** Provider-neutral `complete_json(system, user, schema) -> BaseModel`,
   HTTPX OpenAI-compatible adapter configured from `Settings`, timeouts, typed `LLMError`, safe
   errors/no key leakage, JSON parsing + Pydantic validation (`extra="forbid"`), bounded retry,
   injection-resistant prompts; structured extractor + hybrid merge with documented precedence,
   conflict flags, unknown preservation, fabricated-value rejection.
7. **Why wrong:** Required for M2-07, blocks M3-12, M4 comparison, and the end-to-end product
   pipeline; M3 cannot demonstrate RAG-vs-LLM without it.
8. **Technical explanation:** Domain code depends on protocol, not vendor SDK. Adapter reads
   `llm_provider`, `llm_model`, `llm_api_key` (`SecretStr`) and timeout from settings; sends
   JSON-schema-constrained request; parses JSON; validates with `schema.model_validate`; rejects
   extra keys because shared models use `extra="forbid"`. Treat caller text as data inside
   delimiters; post-validate age bounds, closed symptom codes, and location aliases; never accept
   diagnosis/treatment fields. Hybrid merge: run regex + LLM; explicit regex values may fill only
   when unambiguous; conflicts flagged and conservative value retained; recompute `missing_fields`
   and set `extraction_method="hybrid"`.
9. **Exact correction:** Add protocol/factory/adapter/prompts and extractor; add deterministic
   fake client in `tests/fakes.py`; test with mocked HTTPX transport (no network).
10. **Suggested code structure:**
    ```text
    src/triage/llm/client.py            # LLMClient Protocol, LLMError, FakeLLMClient optionally
    src/triage/llm/provider_factory.py  # create_llm_client(settings) -> HTTPX adapter
    src/triage/llm/prompts.py           # extraction/merge prompts, delimiter sanitization
    src/triage/nlp/extractor.py         # LLM extractor + hybrid merge + validation
    tests/unit/test_llm_client.py
    tests/unit/test_extraction.py
    tests/fakes.py                      # FakeLLMClient
    ```
11. **Tests required:** valid JSON -> model; malformed JSON -> `LLMError`; extra key rejected;
    missing key/timeout/server error -> typed error without secret in message/log; fake client
    offline; invented location/age/symptom/consciousness rejected; prompt injection text treated
    as data; hybrid precedence/conflict/missing recompute; extraction_method values.
12. **Acceptance criteria:** No network in default tests; no hardcoded key; all tests pass; fake
    enables M3-12 dry-run; real adapter exercised only with configured credentials (slow test).
13. **Dependencies:** M2-04, M1 `Settings`, M1 contracts.
14. **Estimated correction time:** 20-26 h (M2-05 5h, M2-06 7h, M2-07 9h).

---

## DEF-M2-004 - Audio dataset, preprocessing and faster-whisper adapter missing

1. **Defect ID:** DEF-M2-004
2. **Affected member:** Member 2
3. **Affected subtasks:** M2-02, M2-08, M2-09
4. **File/function:** `data/audio/manifest.jsonl`, `src/triage/speech/{audio.py,whisper_adapter.py}`
   (missing)
5. **Current behavior:** `data/audio/.gitkeep` only; no audio files/manifest/generator; no audio
   validation/decoding; no ASR adapter.
6. **Expected behavior:** 30-50 synthetic clips (clean + noisy) with manifest and gold transcripts,
   audio gitignored, reproducible generation metadata, no real PII; `AudioInput` preprocessing
   (size/duration/type validation, decode, mono, 16 kHz, float32, typed errors); `FasterWhisperAdapter`
   with lazy/cached model, language handling, empty/error handling, timing/metadata, fake model tests.
7. **Why wrong:** Audio input path cannot function; M1 `/api/emergency/audio` and M3 orchestrator
   audio path have only fakes; M2-10 WER cannot be computed.
8. **Technical explanation:** Validate size/extension/MIME and duration (0.5-120 s per guide).
   Decode WAV with stdlib `wave`/`soundfile`; optional ffmpeg for mp3/m4a/ogg with explicit typed
   failure if unavailable. Convert stereo to mono by averaging, resample to 16 kHz (linear or
   scipy/soundfile), float32 shape `(n,)`. Faster-whisper adapter lazy-loads `WhisperModel(model_size,
   device, compute_type)`, caches per process, passes samples/language/beam_size/VAD, joins
   segments, measures runtime, returns `TranscriptResult`; empty text -> `status="empty"`, model
   failure -> typed `ASRUnavailableError`/error status. CPU int8 `base`/`small` is reasonable for a
   student laptop; `small` needs roughly 1-2 GB RAM and slower CPU inference; document chosen model
   and requirements; do not download in CI.
9. **Exact correction:** Generate designed synthetic audio (TTS or synthetic formant/noise clips)
   with seed and manifest; implement preprocessing and adapter; align ASR input signature with
   contract (see DEF-X-001).
10. **Suggested code structure:**
    ```text
    scripts/generate_audio.py
    data/audio/manifest.jsonl        # audio_id, file, condition, language, sample_rate, channels,
                                     # duration_sec, gold_transcript, engine, params, checksum
    src/triage/speech/audio.py       # AudioInput dataclass, preprocess_audio()
    src/triage/speech/whisper_adapter.py # FasterWhisperAdapter
    tests/unit/test_asr.py
    ```
11. **Tests required:** tiny generated WAV decodes to float32 mono 16k; unsupported type/size/
    duration rejected with typed errors; fake model returns transcript/metadata; empty segments ->
    `empty`; model exception -> typed failure; lazy init/cache; manifest schema/count/conditions;
    audio files not tracked in Git when required.
12. **Acceptance criteria:** All offline tests pass; manifest loads; optional real-model test
    documented and marked slow; no real patient data.
13. **Dependencies:** M2-01; M1 contracts; optional `soundfile`/ffmpeg.
14. **Estimated correction time:** 22-30 h (M2-02 10h, M2-08 5h, M2-09 9h).

---

## DEF-M2-005 - WER and extraction metrics missing

1. **Defect ID:** DEF-M2-005
2. **Affected member:** Member 2
3. **Affected subtasks:** M2-10, M2-11
4. **File/function:** `src/triage/evaluation/asr_metrics.py`,
   `src/triage/evaluation/extraction_metrics.py` (missing)
5. **Current behavior:** No metric code; no hand-calculated tests; `jiwer`/`scikit-learn` unused.
6. **Expected behavior:** Normalized JiWER WER (per-clip/aggregate/condition grouping, empty
   reference handling, WER vs CER documented); extraction per-field/class P/R/F1 (micro/macro),
   missing-field accuracy, null handling, fabricated-value rate, exact set match, zero-division
   safe, aligned predictions/gold.
7. **Why wrong:** Evaluation requirements and M4 runner depend on these modules; no way to report
   honest measurements.
8. **Technical explanation:** Apply identical normalization to reference/hypothesis before JiWER.
   WER = (S+D+I)/N; return `None` or explicit error when reference is empty (do not silently 0).
   Extraction metrics align by index after asserting equal lengths; union label sets; use
   `zero_division=0`; fabricated rate = predicted non-null values absent/mismatched vs gold where
   gold says unknown/absent (per field, documented definition). `missing_fields` accuracy compares
   canonical derived lists.
9. **Exact correction:** Implement both modules with pure functions and export via
   `evaluation/__init__.py`; add hand-calculated tests.
10. **Suggested code structure:**
    ```text
    src/triage/evaluation/asr_metrics.py         # normalize_for_wer(), compute_wer(), aggregate_wer()
    src/triage/evaluation/extraction_metrics.py  # extraction_report(gold, pred) -> dict/typed model
    tests/evaluation/test_asr_metrics.py
    tests/evaluation/test_extraction_metrics.py
    ```
11. **Tests required:** hand-calculated WER (`a b c d` vs `a x c` = 0.5); normalization digits/
    danda/whitespace; empty reference; per-condition grouping; exact P/R/F1 fixtures; missing-field
    accuracy; null/unknown handling; fabricated-value examples; zero-division; unequal length
    rejection.
12. **Acceptance criteria:** All hand-calculated fixtures pass exactly; functions callable by M4
    runner/CLI; docs state WER is word-level, not CER.
13. **Dependencies:** M2-01 (data), M2-02 (audio), M2-04..07 (predictions).
14. **Estimated correction time:** 7-9 h.

---

## DEF-M2-006 - Error analysis, docs, shared fakes and integration support missing

1. **Defect ID:** DEF-M2-006
2. **Affected member:** Member 2
3. **Affected subtasks:** M2-12, M2-13
4. **File/function:** `docs/09_ASR_IMPLEMENTATION.md`, `docs/10_NLP_EXTRACTION.md`,
   `tests/fakes.py`, `tests/integration/` (M2 coverage)
5. **Current behavior:** Docs still say full-system status `Planned`; no measured metrics/error
   analysis; `tests/fakes.py` lacks `FakeASRService`/`FakeLLMClient`/extractor fakes; no real M2
   adapter integration tests.
6. **Expected behavior:** Docs updated with actual model/config and measured dev results only;
   error categories (Banglish, incomplete, negation, spelling); reproducible commands; shared fakes
   and integration tests with M3 orchestrator/M4 runner; viva notes.
7. **Why wrong:** Honesty/reproducibility requirement; integration cannot be validated without
   shared fakes/adapters; docs contradict repository state.
8. **Technical explanation:** Run evaluation scripts only after implementing modules; record n,
   split hash, model config, and per-clip failures; never fabricate scores. Provide deterministic
   fakes for ASR/LLM/extractor matching protocols so M1/M3/M4 tests can import them.
9. **Exact correction:** Add fakes to `tests/fakes.py`; add integration test constructing
   `TriageOrchestrator` with real M2 extractor/normalization and fake LLM/ASR; update docs with
   measured values and error analysis; add viva notes.
10. **Suggested code structure:** Shared fakes in `tests/fakes.py`; `tests/integration/
    test_m2_m3_pipeline.py`; docs updates.
11. **Tests required:** Shared fakes satisfy protocols; orchestrator text pipeline uses real
    normalization+regex extractor; audio pipeline uses fake ASR; documented commands reproduce
    metrics; no docs claim unrun numbers.
12. **Acceptance criteria:** `ruff`, `ruff format --check`, `mypy`, `pytest` pass; docs match code;
    viva questions answered in docs.
13. **Dependencies:** M2-01..11.
14. **Estimated correction time:** 12-16 h.

---

## DEF-M2-007 - Normalization branch unmerged and not exported

1. **Defect ID:** DEF-M2-007
2. **Affected member:** Member 2
3. **Affected subtask:** M2-03 / M2-13
4. **File/function:** `origin/feat/nlp-normalization:src/triage/nlp/normalize.py`,
   `src/triage/nlp/__init__.py`
5. **Current behavior:** Work exists only on branch `feat/nlp-normalization` (`91a584a`); `main`
   and `salman` do not contain it; `nlp/__init__.py` remains a TODO placeholder.
6. **Expected behavior:** Merged to the agreed integration branch; exported modules; docs updated.
7. **Why wrong:** Unmerged work is invisible to M3/M4 and CI on `main`; the user's `salman` branch
   contains none of it.
8. **Technical explanation:** Branch is one commit ahead of `origin/main`; fast-forward/merge with
   review; no force-push; export `normalize_text`, `normalize_for_matching`, `NormalizedText`.
9. **Exact correction:** Open/complete PR to merge `feat/nlp-normalization`, update
   `nlp/__init__.py`, update `docs/10` status, then rebase/update `salman`.
10. **Suggested code structure:** `nlp/__init__.py` re-exports; no new modules.
11. **Tests required:** Existing 19 tests run in `main`; import from `triage.nlp` works.
12. **Acceptance criteria:** Branch merged; full suite includes 19 more passing tests; Ruff/mypy
    pass.
13. **Dependencies:** None (branch already based on current `main`).
14. **Estimated correction time:** 1-2 h.

---

## DEF-M3-001 - Resource safety rules fail open when catalogs are absent

1. **Defect ID:** DEF-M3-001
2. **Affected member:** Member 3
3. **Affected subtask:** M3-10 (and M3-08 wiring)
4. **File/function:** `src/triage/safety/rules.py:check_sr11_ambulance_availability` (1536-1571),
   `check_sr13_hospital_eligibility` (1619-1667), `check_sr15_no_eligible_substitution`
   (1699-1761), `_evaluate_all` (1931-1940); `src/triage/agent/orchestrator.py:176-177, 205-214`
5. **Current behavior:** With no catalogs (default), SR-11/13/15 pass; probe showed orchestrator
   recommending `amb-busy` and `hosp-closed` with `blocked=False`, no flags.
6. **Expected behavior:** Fail closed: if a selected ambulance or ranked hospital is present and
   the validator has no catalog to verify it against, return `blocked=True` with an explicit flag
   (e.g. `unverified_resource` or `ineligible_*_selected`).
7. **Why wrong:** Violates the stated fail-closed safety principle and the requirement that
   unavailable/ineligible resources cannot be selected. Docs mark SR-11/SR-13 COMPLETE while
   checks are conditional.
8. **Technical explanation:** Catalog checks use `if catalog is not None`, so missing context is
   treated as success (fail-open). The orchestrator makes catalogs optional, so a defective M4
   service can select an invalid resource and the safety layer accepts it.
9. **Exact correction:** Option A (preferred): require `ambulance_catalog`/`hospital_catalog` in
   `DeterministicSafetyValidator` and `TriageOrchestrator` (or load from M1 repositories/CSV), and
   block when catalog missing and draft has selected/ranked resources. Option B: in SR-11/13/15,
   `if catalog is None: return RuleOutcome(passed=False, blocked=True, flag="unverified_resource",
   ...)` whenever the draft contains the resource; add flag code to `ALLOWED_FLAG_CODES` and
   summary filter. Update tests that construct orchestrator without catalogs to inject catalogs
   or expect blocking. Update `docs/14` mapping.
10. **Suggested code structure:**
    ```python
    def check_sr11_ambulance_availability(draft, *, ambulance_catalog=None):
        amb = draft.ambulance
        if amb is None or amb.selected_ambulance_id is None:
            return RuleOutcome(rule_id="SR-11", passed=True)
        if ambulance_catalog is None:
            return RuleOutcome(rule_id="SR-11", passed=False,
                               flag="unverified_resource", blocked=True)
        ...
    ```
11. **Tests required:** orchestrator with busy ambulance + closed hospital and no catalogs ->
    `blocked=True`, flags non-empty, summary omits/blocked resources; same with catalogs ->
    `ineligible_*`; direct rules with catalog None; existing happy-path tests updated to inject
    catalogs.
12. **Acceptance criteria:** No code path can select a resource without a catalog verification;
    all safety tests pass; docs reflect real status.
13. **Dependencies:** M4/M1 catalog data; test fixture updates.
14. **Estimated correction time:** 4-6 h.

---

## DEF-M3-002 - SR-06 text conflict coverage incomplete (Bangla breathing phrases)

1. **Defect ID:** DEF-M3-002
2. **Affected member:** Member 3
3. **Affected subtask:** M3-10
4. **File/function:** `src/triage/safety/rules.py:251-298` patterns,
   `check_sr06_field_conflicts` (1013-1135)
5. **Current behavior:** `শ্বাস নিতে কষ্ট হচ্ছে।` and `শ্বাস নিতে কষ্ট হচ্ছে না।` both yield
   `unparsed_statement`; neither classifies breathing polarity. Other synonym/idiom phrasings also
   unparsed. (Docs mark SR-06 PARTIAL.)
6. **Expected behavior:** Recognize explicit Bangla/Banglish/English positive and negative
   breathing statements, detect conflicts with extracted `breathing`, and keep unknown/uncertain
   escalation.
7. **Why wrong:** A caller statement clearly indicating breathing difficulty (or its negation)
   is not matched; conflict is only incidentally escalated as unparsed. Reduces accuracy and
   weakens defined conflict rule.
8. **Technical explanation:** `_NEG_ABNORMAL_BREATHING_PATTERNS` requires `কষ্ট` followed directly
   by `নেই|নাই|না`, missing `কষ্ট হচ্ছে না`; `_ABNORMAL_OR_NEG_NORMAL_BREATHING_PATTERNS` requires
   `শ্বাস` directly followed by `কষ্ট`, missing `শ্বাস নিতে কষ্ট`. Add phrase variants with optional
   `হচ্ছে`/`নিতে` and maintain precedence: negated-abnormal -> normal, abnormal -> abnormal.
9. **Exact correction:** Extend pattern tuples with `শ্বাস\s*নিতে\s*কষ্ট(?:\s*হচ্ছে)?\s*(?:না|নাই|নেই)`
   (negative) and `শ্বাস\s*নিতে\s*কষ্ট(?:\s*হচ্ছে)?` (positive), plus `শ্বাস\s*নিতে\s*পারছে\s*না`,
   `শ্বাস\s*নিচ্ছে\s*না`, Banglish variants; add them before positive-normal; add tests for
   conflict with `NORMAL`/`DIFFICULT`/`ABSENT`. Keep `unparsed_statement` for truly unknown text.
10. **Suggested code structure:** Ordered pattern tuples in `rules.py`; parameterized test table.
11. **Tests required:** `শ্বাস নিতে কষ্ট হচ্ছে।` vs fields breathing=NORMAL -> `field_conflict`;
    `শ্বাস নিতে কষ্ট হচ্ছে না।` vs NORMAL -> no conflict and no abnormal; vs DIFFICULT -> conflict;
    Bangla/Banglish/English negated variants; uncertain phrases still escalate.
12. **Acceptance criteria:** Listed phrases classify correctly; remaining unknowns escalate; no
    priority lowering; docs updated.
13. **Dependencies:** None.
14. **Estimated correction time:** 4-6 h.

---

## DEF-M3-003 - Optional LLM explanation path not implemented (disabled by design)

1. **Defect ID:** DEF-M3-003
2. **Affected member:** Member 3
3. **Affected subtask:** M3-09
4. **File/function:** `src/triage/agent/orchestrator.py:201-204, 260-285`;
   `src/triage/agent/prompts.py`; `src/triage/agent/schemas.py:151-156`
5. **Current behavior:** `TriageOrchestrator` always uses template summary; injected LLM never
   called; flag `llm_explanation_disabled` when requested.
6. **Expected behavior (per task):** Optional LLM explanation behind config with validated
   `LLMExplanation`, citation validation, deterministic fallback on error/malformed output, no
   invented citations/claims.
7. **Why wrong:** Functionality deliverable M3-09 is not present; however disabling is safer and
   explicitly documented. Needs either implementation or formal scope ratification.
8. **Technical explanation:** To implement safely: call injected `LLMClient.complete_json` only
   with sanitized context; validate response with `LLMExplanation` (`extra="forbid"`), verify every
   citation is in retrieved IDs using `validate_citations`, reject diagnosis/treatment/review-bypass
   patterns, and fall back to template on any failure. Otherwise record decision in status docs.
9. **Exact correction:** Preferred (if approved): add `_try_llm_summary()` with try/except,
   validation, citation check, template fallback, model_info metadata, tests with fake clients
   (valid, invented citation, malformed, exception, injection). Alternative: formally mark M3-09
   as "intentionally not implemented; template-only" in roadmap/DoD with supervisor sign-off.
10. **Suggested code structure:** `orchestrator._compose_summary` branches to `_try_llm_summary`
    only when `allow_llm_explanation` and injected client; helper returns `(text, citations, mode)`.
11. **Tests required:** see 9; in either case tests must prove no auto-approval, no invented
    citation, fallback on failure, prompt-injection safe.
12. **Acceptance criteria:** Either validated optional path passes all tests or approved design
    decision documented and M3-09 closed as intentionally-disabled with traceability.
13. **Dependencies:** M2 LLM client; team approval.
14. **Estimated correction time:** 6-8 h if implement; 1 h if ratify decision.

---

## DEF-M3-004 - Retrieval evaluation lacks real E5 results, approved labels, reproducible runner

1. **Defect ID:** DEF-M3-004
2. **Affected member:** Member 3 (with M4 runner, second reviewer)
3. **Affected subtask:** M3-06
4. **File/function:** `src/triage/evaluation/retrieval_metrics.py`,
   `data/protocols/retrieval_eval_queries.jsonl`, `scripts/run_evaluation.py` (TODO),
   `tests/evaluation/test_retrieval_metrics.py:194-244`
5. **Current behavior:** Metrics and hand-calculated tests exist; one pytest measures fake-embedder
   retrieval and asserts broad ranges; no real E5 results; all 36 labels `pending_second_member_review`;
   no CLI/artifact.
6. **Expected behavior:** Reproducible dev evaluation with real model or clearly documented
   fake-model result artifact, approved labels, exact measured P@K/R@K/MRR/citation correctness,
   model/chunk config recorded.
7. **Why wrong:** Task requires actual measured development results; docs contain score ranges but
   no runnable report/artifact; real model quality unknown.
8. **Technical explanation:** Add a loader that maps query labels (doc-level) to retrieved doc IDs
   and calls `evaluate_retrieval`; write JSON/Markdown metrics with `n`, `k`, model, chunk
   settings, corpus checksum, and per-query details. Run once after labels reviewed; if E5 weights
   unavailable, mark blocked and record fake-embedder run as diagnostic only.
9. **Exact correction:** Implement `scripts/run_evaluation.py` retrieval command (or M3 helper
   CLI under `scripts/`), run with E5 cache or documented fake, write `experiments/<run>/`
   artifacts, add second-member review of labels.
10. **Suggested code structure:** `scripts/run_evaluation.py --retrieval`,
    `evaluation/retrieval_metrics.py`; artifact `metrics.json`; docs update.
11. **Tests required:** deterministic CLI with fake embedder; schema check artifact; exact
    hand-calculated metrics already present; test label approval status.
12. **Acceptance criteria:** Reproducible command produces artifact; docs report exact measured
    values + config; real-model run either completed or explicitly blocked with environment reason.
13. **Dependencies:** cached E5 weights; second reviewer; M4 runner ownership agreement.
14. **Estimated correction time:** 4-6 h plus human review.

---

## DEF-M3-005 - RAG vs LLM-only experiment results absent (blocked)

1. **Defect ID:** DEF-M3-005
2. **Affected member:** Member 3 (blocked by Member 2)
3. **Affected subtask:** M3-12
4. **File/function:** `src/triage/evaluation/rag_vs_llm_experiment.py`
5. **Current behavior:** Harness implemented and fake dry-run tested; real run returns `NOT_RUN`;
   human rubric slots pending; agreement not computed.
6. **Expected behavior:** Real model run on 15 dev tasks in both conditions, raw outputs/judgments,
   human scoring, agreement (Cohen's kappa), groundedness/citation analysis.
7. **Why wrong:** Deliverable requires actual results; currently no results exist (honestly
   labelled). Blocks M3-13/viva claims.
8. **Technical explanation:** Harness correctly enforces same tasks/tool outputs/model, rejects
   fake clients for real mode, checks API-key readiness, writes artifacts. Remaining work is
   external: M2 LLM adapter + key + human scoring.
9. **Exact correction:** After DEF-M2-003: configure `.env`, run `rag_vs_llm_experiment.main`
   (real mode path/CLI), collect two-rater rubric scores via artifact, compute
   `compute_human_rubric_agreement`, report raw judgments/agreement/limitations.
10. **Suggested code structure:** Existing harness plus a completed artifact under
    `experiments/` (gitignored; summarize in docs with config).
11. **Tests required:** Existing 9 tests; add a CLI path for real mode with explicit readiness
    checks (no accidental fake); scoring export/import test.
12. **Acceptance criteria:** Real run completed and reproducible; human scores and kappa recorded;
    no fabricated numbers; docs updated.
13. **Dependencies:** DEF-M2-003 (LLM adapter), provider credentials, two human raters.
14. **Estimated correction time:** 1-2 h run + 6-8 h scoring/reporting after M2 dependency.

---

## DEF-M3-006 - Protocol corpus not approved; default approved index empty

1. **Defect ID:** DEF-M3-006
2. **Affected member:** Member 3 (with supervisor/team)
3. **Affected subtask:** M3-01
4. **File/function:** `data/protocols/provenance.json` (all `approval_status="draft"`),
   `src/triage/rag/chunker.py:load_protocol_corpus`
5. **Current behavior:** 6 synthetic docs with verified checksums exist; all draft, source_url null;
   default loader returns zero docs; validate_data warns.
6. **Expected behavior:** Supervisor-approved educational protocol corpus (or documented approved
   draft-equivalent) with provenance and checksums.
7. **Why wrong:** Production index cannot be built without `--include-drafts`; approval is part of
   DoD.
8. **Technical explanation:** Loader correctly excludes non-approved docs; this is a governance
   dependency, not code error.
9. **Exact correction:** Team/supervisor review each doc; update `approval_status` to `approved`
   (or replace with licensed public educational content), update `license_or_permission`/URLs,
   recompute SHA-256 checksums, re-run validation/build index.
10. **Suggested code structure:** `data/protocols/provenance.json`; `README.md`; review record.
11. **Tests required:** Existing checksum/approval tests; add test that at least 5 approved docs
    load after approval.
12. **Acceptance criteria:** Approved docs >= 5; default `load_protocol_corpus` and `build_index`
    produce 30+ chunks; provenance complete.
13. **Dependencies:** Supervisor/team approval.
14. **Estimated correction time:** 2-4 h team review.

---

## DEF-M3-007 - Orchestrator lacks entry status guard; partial persistence possible

1. **Defect ID:** DEF-M3-007
2. **Affected member:** Member 3 (with M1)
3. **Affected subtask:** M3-08 / M3-11
4. **File/function:** `src/triage/agent/orchestrator.py:669-783` (`process`),
   `840-887` (`recompute`), `637-654` (persist order)
5. **Current behavior:** `process()` does not reject a case whose status is not `RECEIVED`. With
   M1 repos, `set_status(PROCESSING)` is skipped for non-RECEIVED; if called on a terminal/pending
   case, recommendation may be saved and `recommendation_created` audited before
   `set_status(PENDING_REVIEW)` raises `ConflictError`. `recompute()` on RECEIVED leaves status
   RECEIVED.
6. **Expected behavior:** Validate entry status; reject non-RECEIVED for `process` (or explicit
   transition), reject recompute unless PENDING_REVIEW/PROCESSING as documented; avoid persisting
   before status can be guaranteed or use a transactional helper.
7. **Why wrong:** Can produce recommendation/audit state inconsistent with case status if called
   outside the API's new-case path; violates expected state machine.
8. **Technical explanation:** API `EmergencyService.submit_*` always creates RECEIVED cases, so
   current HTTP path is safe, but the orchestrator protocol is public and should self-protect.
   M1's `SQLiteCaseRepository.set_status` enforces transitions only on the status update call.
9. **Exact correction:** At start of `process`, if `self._case_repo is not None`: load current
   case, raise `ConflictError` unless `RECEIVED`; set PROCESSING before side effects (and abort
   on failure). In `recompute`, only permit `PENDING_REVIEW` or `PROCESSING`; if `PROCESSING`,
   set PENDING_REVIEW at end; reject `RECEIVED`/terminal. Longer term: add transactional M1
   helper `commit_recommendation(case_id, recommendation, status, audit_events)`.
10. **Suggested code structure:** guard method `_require_processable(case_id)`; M1
    `SQLiteRecommendationRepository.save` + case status transaction.
11. **Tests required:** `process` on PENDING_REVIEW/APPROVED/REJECTED raises ConflictError before
    any audit/recommendation mutation; `recompute` on RECEIVED rejected; real SQLite integration
    tests for terminal status.
12. **Acceptance criteria:** No partial state on invalid status; existing tests still pass.
13. **Dependencies:** M1 transactional helper for full atomicity.
14. **Estimated correction time:** 2-3 h (orchestrator) + 4-6 h M1 transaction.

---

## DEF-M3-008 - Documentation contradictions / stale status

1. **Defect ID:** DEF-M3-008
2. **Affected member:** Member 3 (plus M1/M2 docs)
3. **Affected subtask:** M3-13
4. **File/function:** `README.md:1, 125-130`, `docs/14_SAFETY_ENGINEERING.md:202-224, 284-286`,
   `docs/project-status.md:34`, `scripts/run_evaluation.py`
5. **Current behavior:** Malformed H1; README status table says RAG/agent/safety Planned and 178
   tests; docs/14 marks SR-11/13 COMPLETE despite DEF-M3-001; project-status integration count 10
   vs actual 13; run_evaluation.py TODO.
6. **Expected behavior:** Accurate, consistent docs matching implementation.
7. **Why wrong:** Misleads reviewers/viva panel; a README claim cannot substitute for verified
   implementation.
8. **Technical explanation:** README appended block merged into H1 without newline; status table
   not updated after M3 merges; counts stale after tests added.
9. **Exact correction:** Fix heading newline; update status table/tests count; change SR-11/13 to
   PARTIAL/CONDITIONAL until DEF-M3-001 fixed; align test counts; document runnable commands or
   mark runner TODO with owner.
10. **Suggested code structure:** Documentation edits only.
11. **Tests required:** Doc consistency check optional; human review.
12. **Acceptance criteria:** README/docs consistent with `pytest` results and rule status.
13. **Dependencies:** DEF-M3-001, M2/M4 status.
14. **Estimated correction time:** 1-2 h.

---

## DEF-X-001 - ASR input contract drift between agreement and orchestrator

1. **Defect ID:** DEF-X-001
2. **Affected members:** Member 2 / Member 3 (with Member 1)
3. **Affected subtasks:** M2-08/M2-09 / M3-07/M3-08
4. **File/function:** `docs/INTERFACE_AGREEMENT.md:303-317`,
   `src/triage/agent/schemas.py:158-164`, `src/triage/agent/orchestrator.py:708-711`,
   `src/triage/api/services.py:161-178`
5. **Current behavior:** Agreement defines `transcribe(audio: AudioInput, *, language, vad_filter)`
   with `preprocess_audio(...) -> AudioInput`; M3 defines/uses
   `transcribe(audio_ref: str, *, language)` and passes a temp file path; `AudioInput` does not
   exist in core.
6. **Expected behavior:** One agreed signature and ownership of audio cleanup, documented and tested.
7. **Why wrong:** M2 implementation following agreement will not be callable by M3 orchestrator;
   integration will fail at wiring time.
8. **Technical explanation:** M1 API deletes temp file after `orchestrator.process` returns, so M3's
   adapter receives a live path during the call. Either (a) agree on `audio_ref` path string and
   update agreement, or (b) define `AudioInput` in core and have M1/orchestrator preprocess before
   calling ASR. Important: preprocess failures must map to typed errors and orchestrator flags.
9. **Exact correction:** Update `INTERFACE_AGREEMENT.md` (with change log) to `transcribe(audio_ref:
   str, ...)` or add `AudioInput`; align M2 adapter and M3 protocol/orchestrator tests; add
   integration test with a real temp WAV through M1 API -> M3 orchestrator -> M2 adapter.
10. **Suggested code structure:** `core/protocols.py` or agent schema single shared protocol;
    remove duplicate protocol definitions where possible.
11. **Tests required:** M1->M3->M2 audio integration with fake/real decoder; contract test
    asserting signatures; cleanup failure tests.
12. **Acceptance criteria:** Single documented signature used by M1/M2/M3; end-to-end audio test
    passes.
13. **Dependencies:** M2-08/M2-09 implementation; team agreement.
14. **Estimated correction time:** 3-5 h (after M2 audio exists).

---

## DEF-X-002 - Default API/storage bypass safety wrappers; non-atomic persistence

1. **Defect ID:** DEF-X-002
2. **Affected members:** Member 1 (primary) / Member 3 (provides wrappers)
3. **Affected subtasks:** M3-10 (SR-17/SR-19), M3-11
4. **File/function:** `src/triage/api/main.py:81, 104-124`,
   `src/triage/api/routes/reviews.py:31-66`, `src/triage/api/services.py:208-242, 260-331`,
   `src/triage/storage/repository.py:1283-1407`, `src/triage/safety/review.py:441-537`
5. **Current behavior:** Default `create_app` injects raw SQLite review/audit repos; HTTP review
   routes accept automated reviewer names (`agent`, `system`, `bot`); M1 `_record_failure` appends
   raw audit and swallows append failures; Guarded wrappers only active when explicitly injected
   (one integration test does). Audit/recommendation/case writes are separate transactions.
6. **Expected behavior:** Default app rejects automated reviewer identities and always redacts
   audit payloads/fails closed; review decision + recommendation + case status + audit commit
   atomically where practical.
7. **Why wrong:** SR-17 end-to-end human-review guarantee and SR-19 redaction/fail-closed are not
   enforced by the default product path; docs acknowledge this as NOT COMPLETE.
8. **Technical explanation:** M1's repo enforces state/duplicate but not reviewer identity; M3's
   GuardedReviewRepository adds the identity check before delegating, so wrapping is sufficient for
   SR-17. For SR-19, wrapping `app.state.audit` with GuardedAuditRepository won't protect direct
   `EmergencyService` references unless the same wrapped repo is passed to it; and audit errors
   from `_record_failure` are swallowed. A combined M1 transaction helper is needed for
   audit-before-persist + save + status atomicity.
9. **Exact correction:** In `create_app` defaults/DI, wrap `audit` and `reviews` (or accept
   protocol types); update `EmergencyService` to use the wrapped audit repo and re-raise audit
   failures; add human-only reviewer check in M1 `SQLiteReviewRepository.record_decision` (or
   enforce at route via GuardedReviewRepository); add transactional method in M1 storage for
   orchestrator finalization.
10. **Suggested code structure:** `api/main.py` wrapper wiring; `storage/repository.py`
    `record_decision_and_audit`; `storage/audit.py` redaction call or wrapped default; type
    annotations accept protocols.
11. **Tests required:** default app `POST /api/reviews/...` with reviewer `agent` -> 409; audit
    payload containing `raw_text`/`sk-...` redacted on every API path; failing audit append in
    failure/update routes fails loudly; transactional failure leaves no orphan state.
12. **Acceptance criteria:** SR-17/SR-19 end-to-end tests pass through default `create_app`
    wiring; docs updated from NOT COMPLETE to verified.
13. **Dependencies:** M1 acceptance of safety wrappers; DEF-M3-007 transaction.
14. **Estimated correction time:** 6-10 h (M1).

---

## DEF-X-003 - Member 4 routing/resources implementation missing (end-to-end blocker)

1. **Defect ID:** DEF-X-003
2. **Affected member:** Member 4
3. **Affected subtask:** Integration dependency for M3-08/M3-13
4. **File/function:** `src/triage/routing/__init__.py`, `src/triage/resources/__init__.py`
5. **Current behavior:** Placeholders only; no A*, Dijkstra, ambulance/hospital services. M3 uses
   local fakes in tests. `data/graph` fixtures exist (authored by M3 commit `815515a`).
6. **Expected behavior:** Heap A* + Dijkstra returning `RouteResult`, deterministic filter-first
   ambulance/hospital services using `data/graph`, catalogs for safety validation.
7. **Why wrong:** Real orchestrator/API pipeline cannot run or produce real recommendations;
   safety catalog checks have no production data source.
8. **Technical explanation:** Implement pure graph functions with admissibility tests (straight-line
   heuristic / speed), filters by status/ED/capacity/facilities, beacons/unreachable exclusion
   reasons; integrate with M1 SQLite repos and M3 orchestrator; supply `AmbulanceInfo`/`HospitalInfo`
   catalogs to `TriageOrchestrator`.
9. **Exact correction:** Implement M4 modules per guide; wire create_app or composition root with
   real `TriageOrchestrator`; load catalogs from SQLite/CSV; test end-to-end.
10. **Suggested code structure:** `routing/{graph.py,astar.py,dijkstra.py}`,
    `resources/{ambulance_service.py,hospital_service.py}` + tests.
11. **Tests required:** known shortest paths, unreachable nodes, heuristic admissibility,
    exclusion reasons, facility filters, route comparison; M3 integration with real services.
12. **Acceptance criteria:** Text/audio pipeline runs against real deterministic M4 services;
    orchestrator tests no longer need M4 fakes; end-to-end API test passes.
13. **Dependencies:** M1 storage/API; M3 orchestrator protocols; data/graph fixtures.
14. **Estimated correction time:** M4 scope (not estimated here; blocks integration).

---

## DEF-X-004 - Branch state problem: `salman` stale; M2 work unmerged

1. **Defect ID:** DEF-X-004
2. **Affected members:** Process / Member 2 (with repo maintainer)
3. **Affected subtask:** M2-03 merge, M2-13, integration branch
4. **File/function:** Git branches `salman` (9322aa7), `origin/main` (aee8eec),
   `origin/feat/nlp-normalization` (91a584a)
5. **Current behavior:** `salman` is 18 commits behind `main` and contains none of M2/M3 work;
   M2's single commit is on a separate unmerged branch. User expected all work in `salman`.
6. **Expected behavior:** Agreed integration branch synced; M2 work merged via reviewed PR;
   branches not force-pushed/reset.
7. **Why wrong:** Audit/integration on `salman` would see none of the work; risk of lost or
   duplicated effort.
8. **Technical explanation:** Branch graph shows `origin/salman` ancestor of `origin/main`; M2
   branch parent is current `main`. Need fast-forward/merge of `main` into `salman` or retire
   `salman` and use PR flow.
9. **Exact correction:** Pull/fast-forward `main`; merge `feat/nlp-normalization` via PR after
   review; update branch protection/process; do not rewrite history.
10. **Suggested code structure:** Git process only.
11. **Tests required:** CI on PR runs full suite (including 19 normalization tests).
12. **Acceptance criteria:** `main` and `salman` agree or documented single integration branch;
    tests run on all PRs.
13. **Dependencies:** Maintainer approval.
14. **Estimated correction time:** 1 h.

---

## Low/Medium Defects Summary

| ID | Member | Subtask | Defect | Severity | Correction | Est. |
|---|---|---|---|---|---|---|
| DEF-X-005 | M3/M1 | M3-07 | `make_validate_safety_tool` constructs `SafetyContext` with default `max_audio_seconds=120`, overriding custom orchestrator setting (documented) | Low | Pass configured max_audio_seconds/max_upload_mb/max_text_chars/confidence threshold through tool args/context | 1 h |
| DEF-X-006 | M1/M3 | M2-04/M3-08 | Location alias resolution is optional and not loaded by default in orchestrator/API; normalization from M2 not used for alias keys | Medium | Load `data/graph/location_aliases.json` in composition root; use M2 `normalize_for_matching` on both alias and location text | 2-3 h |
| DEF-M3-009 | M3 | M3-12 | `RagVsLlmTask.to_patient_fields` sets `location_text` to node ID | Low | Use synthetic caller location text field or derive readable location separately | 0.5 h |
| DEF-M3-010 | M3 | M3-13 | `docs/14` test mapping says SR-13 coverage etc. accurate; `docs/project-status` integration count stale (10 vs 13) | Low | Update counts/status tables | 0.5 h |
| DEF-M3-011 | M3 | M3-12 | `_is_fake_llm_client` heuristic rejects classes defined in `__main__` or modules with "test"; a genuine client named e.g. `TestClient` could be rejected; minor | Low | Use explicit protocol capability/config flag rather than name heuristics (keep defense-in-depth) | 1 h |
