# Correction Roadmap and Revised Development Plan

Audit date: 2026-12-28
This plan preserves the original 13-subtask structure for Member 2 (M2-01..M2-13) and Member 3
(M3-01..M3-13). No requirement is removed. Corrections are proposed to existing code and to
missing deliverables; source files have not been modified during this audit.

## 1. Revised Task Structure Decision

The original 13-subtask breakdown remains appropriate and traceable. Required clarifications:

1. **M3-09 (optional LLM explanation):** the team must explicitly ratify either (a) the current
   safety decision "LLM free text disabled in product; deterministic template only" and close
   M3-09 as intentionally-disabled, or (b) implement the bounded optional LLM path with
   `LLMExplanation` validation, citation verification, and fallback. Do not silently drop the task.
2. **M3-06/M3-12 dependencies:** both depend on M2-05/M2-06 (LLM adapter) and human review; track
   them as blocked, not complete, until real runs happen.
3. **M3-01 approval:** approval of protocol drafts is a supervisor/team gate, not a coding task;
   keep it visible as a milestone.
4. **Cross-member ownership:** SR-17/SR-19 end-to-end fixes require Member 1 changes in
   `src/triage/storage/` and `src/triage/api/`; keep them under M1's integration task but track
   them against M3-10/M3-11 acceptance.
5. **M4 fixtures:** `data/graph/*` (authored in M3 commit `815515a`) is M4-facing integration
   data; assign formal ownership to M4/M1 for maintenance to avoid boundary drift.
6. **Git workflow:** merge M2's normalization branch and decide a single integration branch
   (`main` recommended; `salman` must not be assumed to contain all work).

## 2. Member 2 Roadmap (Remaining ~89 h)

### 2.1 Implementation order and dependencies

| Order | Task | Depends on | Est. h | Required files | Required tests | Deliverable |
|---:|---|---|---:|---|---|---|
| 0 | Merge M2-03 branch | review | 1-2 | `nlp/__init__.py` export, docs/10 status | 19 existing tests on main | `normalize` visible on main/salman |
| 1 | M2-01 Text scenarios | M1 contracts, docs/08 | 12 | `scripts/generate_scenarios.py`, `data/scenarios/text/{train,dev,test}.jsonl`, `splits.json`, `REVIEW.md` | `tests/unit/test_scenarios_dataset.py`, `validate_data.py` | 200 labelled scenarios, 7 categories, 3 languages, no leakage |
| 2 | M2-04 Regex extractor | M2-03, M2-01, location aliases | 12 | `nlp/regex_extractor.py`, exports | `tests/unit/test_extraction.py` | Deterministic baseline with negation/conflict handling |
| 3 | M2-05/06 LLM client + adapter + prompts | M2-04, M1 settings | 12 | `llm/{client.py,provider_factory.py,prompts.py}`, `tests/fakes.py` fake | `tests/unit/test_llm_client.py` with mocked transport | Provider-neutral client, safe errors, key protection |
| 4 | M2-07 Structured + hybrid extractor | M2-04, M2-05/06 | 9 | `nlp/extractor.py` | extraction tests (invented values, injection, conflicts) | Structured/hybrid extraction, `extraction_method` |
| 5 | M2-02 Audio dataset | M2-01 | 10 | `scripts/generate_audio.py`, `data/audio/manifest.jsonl` (audio gitignored) | manifest schema/count/condition tests | 30-50 clips with gold transcripts/clean+noisy |
| 6 | M2-08 Audio preprocessing | M2-02 | 5 | `speech/audio.py` (`AudioInput`, `preprocess_audio`) | `tests/unit/test_asr.py` | Validated float32 mono 16 kHz audio |
| 7 | M2-09 faster-whisper adapter | M2-08, DEF-X-001 decision | 9 | `speech/whisper_adapter.py` | fake-model tests, optional slow real test | `TranscriptResult` with metadata/errors |
| 8 | M2-10 WER metrics | M2-02, M2-09 | 4 | `evaluation/asr_metrics.py` | hand-calculated WER tests | Per-clip/aggregate/condition WER |
| 9 | M2-11 Extraction metrics | M2-01, M2-04..07 | 4 | `evaluation/extraction_metrics.py` | hand-calculated P/R/F1/fabricated tests | Extraction evaluation report |
| 10 | M2-12 Error analysis + docs | M2-01..11 | 7 | `docs/09`, `docs/10`, error analysis section | reproducible eval run | Measured results only + limitations |
| 11 | M2-13 Integration/viva | all | 7 | shared fakes in `tests/fakes.py`, integration tests, viva notes | M2-M3 orchestrator integration | End-to-end M2 adapters wired |

Total remaining: ~89-96 h (plus merge). Recommended parallelization: M2-01 → M2-04 is the critical
path; M2-02/08 can start after M2-01; LLM work can proceed once M2-04 exists; M2-09 needs the
DEF-X-001 interface decision first.

### 2.2 Learning prerequisites (in order)

Python typing/JSON/regex; Pydantic validation; speech recognition/Whisper and faster-whisper
APIs (lazy load, beam size, VAD); Bangla Unicode/normalization; HTTPX and provider-neutral
structured JSON outputs; JiWER/WER math; scikit-learn precision/recall/F1; pytest mocking.

### 2.3 Member 2 deliverables and milestones

- **Milestone 2A (data + baseline):** M2-01 and M2-04 complete; `validate_data.py` passes; regex
  baseline produces `PatientFields` with no fabricated values.
- **Milestone 2B (LLM/hybrid):** M2-05..07 complete; offline fake tests pass; M3-12 readiness
  check turns ready once API key configured.
- **Milestone 2C (ASR):** M2-02/08/09 complete; audio endpoint -> orchestrator integration test
  passes with fake model; real model smoke test documented.
- **Milestone 2D (evaluation + docs):** M2-10..13 complete; measured metrics and error analysis
  documented; shared fakes available to M3/M4.

## 3. Member 3 Roadmap (Remaining ~28-40 h + blocked experiment)

| Order | Task | Defect refs | Depends on | Est. h | Files | Tests / acceptance |
|---:|---|---|---|---:|---|---|
| 1 | Fix resource-safety fail-open | DEF-M3-001 | M4/M1 catalogs or explicit catalog requirement | 5 | `safety/rules.py`, `agent/orchestrator.py`, `docs/14` | busy/closed resources blocked without catalog; all safety tests updated |
| 2 | Close SR-06 Bangla breathing gap | DEF-M3-002 | — | 5 | `rules.py` patterns + tests | probe phrases classify correctly; unknown still escalates |
| 3 | Orchestrator status guard + atomicity | DEF-M3-007 | M1 transactional helper | 3 + 5 (M1) | `orchestrator.py`, M1 storage | invalid status raises before mutations; atomic finalization test |
| 4 | Wire safety wrappers by default | DEF-X-002 | M1 API/storage | 8 (M1) | `api/main.py`, routes, services, storage | default app rejects bot reviewer; all audit paths redacted/fail-closed |
| 5 | ASR interface agreement fix | DEF-X-001 | M2-08/09 or M3 decision | 3-5 | `INTERFACE_AGREEMENT.md`, agent schema, tests | single signature; integration audio test |
| 6 | Retrieval eval runner + real E5 run | DEF-M3-004 | E5 weights, reviewer | 5 + review | `scripts/run_evaluation.py`, artifacts, docs | reproducible metrics artifact with config |
| 7 | M3-09 decision / implementation | DEF-M3-003 | team approval, M2 LLM | 1 or 7 | docs or `orchestrator.py` | ratified or tested optional path |
| 8 | Protocol corpus approval | DEF-M3-006 | supervisor | 3 | `data/protocols/provenance.json` | >=5 approved docs; default index builds |
| 9 | M3-12 real experiment | DEF-M3-005 | M2 LLM, credentials, 2 raters | 7 | experiment artifact, docs | real results, human rubric, kappa, no fabrication |
| 10 | Docs/README cleanup | DEF-M3-008 | above statuses | 2 | `README.md`, docs/14, project-status | consistent status/counts |
| 11 | M3-13 integration support | DEF-X-003 | M2+M4 | 6 | composition root, docs, viva | real end-to-end test with M1/M2/M4 |

Immediate M3 actions that do not depend on other members: DEF-M3-001 (with explicit fail-closed
handling and test updates), DEF-M3-002, DEF-M3-007 entry guard, DEF-M3-008 docs. These should be
done first because they are safety-critical and self-contained.

## 4. Cross-Member Milestones (Blockers First)

1. **M0 - Repository hygiene (1-2 h):** merge `feat/nlp-normalization`; sync `main`/`salman`;
   confirm single integration branch; keep CI gates (`ruff`, `ruff format`, `mypy`, `pytest`,
   `check_sensitive_files`).
2. **M1 - Contract decision (2 h):** resolve DEF-X-001 ASR signature; ratify M3-09; confirm
   required-facility and catalog ownership.
3. **M2 - M1 wiring (8-12 h):** default `create_app` injects `GuardedAuditRepository` and
   `GuardedReviewRepository` / human-only check; transactional finalization helper; audit errors
   propagate; M1's `EmergencyService` uses wrapped audit.
4. **M3 - M4 implementation (M4 scope):** A*/Dijkstra, ambulance/hospital services, catalogs from
   `data/graph`/SQLite; wire real `TriageOrchestrator` in composition root.
5. **M4 - Real end-to-end tests:** text and audio flows through M1 API → M3 orchestrator → M2
   adapters → M4 services → safety → pending review → human approve/reject with ordered audit.
6. **M5 - Evaluation:** M2 metrics + M4 runner; retrieval dev evaluation with approved labels;
   RAG-vs-LLM experiment with human rubric; report actual results only.

## 5. Risks to Existing Work

- Changing SR-11/13/15 to fail closed will break existing orchestrator tests that omit catalogs;
  update tests to inject catalogs or expect blocking. Preserve valid orchestrator flow and existing
  safety tests.
- Wiring Guarded repositories changes API defaults; verify existing API tests that use
  `FakeOrchestrator` and review routes still pass (reviewer names like `"op-01"` remain valid;
  automated names rejected).
- Merging M2 normalization must not alter existing `main` behavior; it is additive.
- Do not modify `src/triage/core/` contracts without updating `INTERFACE_AGREEMENT.md` and tests.

## 6. Approval Checkpoint

No source code has been changed in this audit. Implementation should begin only after approval of:
1. the M2-first roadmap (M2-01 → M2-04 → M2-05/06 → M2-07 → ASR), and
2. the immediate M3 safety fixes (DEF-M3-001, DEF-M3-002, DEF-M3-007), and
3. M1 wiring of safety wrappers (DEF-X-002) plus the DEF-X-001 interface decision.
