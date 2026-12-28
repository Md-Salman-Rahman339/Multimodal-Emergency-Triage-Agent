# Member 3 Code Audit - RAG, AI Agent, Protocol Retrieval and Safety Engineering

Audit date: 2026-12-28
Auditor: Senior engineering audit (offline repository inspection + test execution)

## 1. Scope and Inspected Evidence

- Member 3 = Shahariar Alom Joy / Shahariar Joy (`feat/member3`, merged into `origin/main` via
  PR merge commits `deb3abb`, `d7e74cc`, `c2137d5`, `ce5569e`, `b1b3470`, `aee8eec`).
- Member 3 commits identified in history:
  - `815515a` feat(routing): add synthetic graph, resources and protocols (fixtures only)
  - `502a1d7` feat(rag): add protocol indexing and retrieval
  - `106b45d` fix(rag): add retrieval metrics and eval queries
  - `39c0add` feat(agent): add bounded tool orchestrator
  - `6365def` feat(safety): add safety rules and audit integration
  - `4a62e13` feat(eval): add RAG vs LLM experiment harness
  - `a4cd319` fix(agent): audit before saving; add Member 3 docs
  - `8a3bf56` docs: add Member 3 summary to README
- `origin/main` = `aee8eec`; working tree clean. `origin/salman` = `9322aa7` (18 commits behind
  `main`, contains no Member 3 work). `origin/feat/member3` is at `8a3bf56`, an ancestor of
  `main`; no unmerged Member 3 commits remain except the merge combination itself.
- GitHub CLI (`gh`) is not installed, so pull-request metadata could not be queried directly.
  Merge commit messages indicate PRs #1-#7 from `feat/member3`/`feat/routing-fixtures`.
- Files inspected: all 38 Member 3-owned files in `src/triage/{rag,agent,safety,evaluation}`,
  `data/protocols/`, `scripts/build_index.py`, `tests/unit/{test_rag,test_agent,test_safety,
  test_t1_fixtures}.py`, `tests/integration/test_audit_integration.py`,
  `tests/evaluation/{test_retrieval_metrics,test_agent_metrics}.py`, `docs/11_*`, `docs/13_*`,
  `docs/14_*`, `docs/member3-viva-notes.md`, `docs/project-status.md`, `README.md`.
- Cross-checked against Member 1 contracts (`src/triage/core/*`), storage/API wiring, and Member 2
  branch (`origin/feat/nlp-normalization`). Member 4 code does not exist yet
  (`src/triage/routing/__init__.py`, `src/triage/resources/__init__.py` are placeholders).

## 2. Commands Executed and Results

| Command | Result |
|---|---|
| `.venv\Scripts\python.exe -m pip install numpy faiss-cpu` | Needed because audit venv lacked `numpy`/`faiss-cpu`; installed `numpy 2.5.5`, `faiss-cpu 1.16.1`. No model weights downloaded. |
| `.venv\Scripts\python.exe -m pytest -q` | **280 passed, 1 warning** (27.16 s). Breakdown: unit 223, API 29, integration 13, evaluation 15. |
| Member 3-only collection | `test_rag.py` 11, `test_retrieval_metrics.py` 6, `test_agent.py` 25, `test_safety.py` 36, `test_audit_integration.py` 9, `test_agent_metrics.py` 9 = **96** (matches docs). |
| `.venv\Scripts\python.exe -m ruff check .` | All checks passed. |
| `.venv\Scripts\python.exe -m ruff format --check .` | 177 files already formatted. |
| `.venv\Scripts\python.exe -m mypy` | 1 error: `src/triage/rag/embedder.py:90` cannot find `sentence_transformers` (not installed in audit venv). Code otherwise checked (47 source files). Not a code defect, but full mypy/real-model verification was blocked in this environment. |
| `scripts/build_index.py --include-drafts --use-fake-embedder --out <temp>` | Built 34 chunks from 6 draft docs, dim 128, corpus checksum `sha256:9da2fb38...`; index files written; temp dir removed afterward. |
| `scripts/check_sensitive_files.py` | Exit 0, no findings. |
| `scripts/validate_data.py` | Failed: `scenarios/text: missing required directory` (M2 gap) and warning `no protocol documents marked approved` (M3 draft status). |
| `scripts/run_evaluation.py` | Exit 0 but file is only `# TODO(owner)`; no evaluation is run. |

## 3. Task-by-Task Audit (M3-01 to M3-13)

| Task ID | Requirement | Evidence / file | Test evidence | Status | Severity | Required correction |
|---|---|---|---|---|---|---|
| M3-01 | 5-10 original synthetic/educational Markdown protocols with headings, scope, provenance (source, permission/license, approval, checksum), no copyrighted/unverified medical claims | `data/protocols/*.md` (6 docs), `provenance.json` (source_url null, draft, SHA-256), `README.md`; checksums verified by `load_protocol_corpus`; docs explicitly disclaim clinical use | `test_load_protocol_corpus_enforces_approval_status_and_checksum`; `test_t1_protocols_are_draft_without_invented_urls`; manual read of docs | PARTIAL | Medium | Obtain team/supervisor review, approve or replace drafts, update checksums/approval status |
| M3-02 | Heading-aware deterministic chunker, size/overlap, stable `doc::cNNNN` IDs, metadata, empty handling, unit tests | `src/triage/rag/chunker.py` (404 lines); verified 34 chunks, max 699 chars, 6 doc IDs | `test_rag.py` chunker deterministic/headings/budget tests | PASS | Low | None required; optional: document overlap test explicitly |
| M3-03 | `intfloat/multilingual-e5-base`, query/passage prefixes, dims, L2 norm, batching, injectable model, fake embedder | `src/triage/rag/embedder.py` (`E5Embedder`, `HashFakeEmbedder`, `l2_normalize`) | `test_e5_embedder_applies_query_and_passage_prefixes_and_normalizes` (spy model); real weights not loaded | PASS (offline); real model NOT VERIFIED | Medium | Cache/run real-model smoke test once weights available; document resource requirements |
| M3-04 | FAISS CPU `IndexFlatIP`, cosine via normalized vectors, persistence, metadata alignment, dim validation, empty index, save/load tests | `src/triage/rag/faiss_store.py` | `test_faiss_store_known_vectors_ranking_roundtrip_and_errors`; `build_index.py` run wrote/loaded index files | PASS | Low | None |
| M3-05 | Retriever: query/top_k validation, embedding, FAISS search, scores, metadata, source attribution, no-result, ordering, duplicates | `src/triage/rag/retriever.py` (`FAISSRetriever`, `build_retrieval_query`, `validate_citations`) | 11 RAG tests incl. retrieval ordering/no-result/citation rejection; integration tests use real retriever with fake embedder | PASS | Low | Note: `min_similarity=None` default returns top-K for out-of-scope queries (documented limitation) |
| M3-06 | Labelled query set (30-60), relevance labels, P@K/R@K/MRR, citation correctness, hand-calculated fixtures, measured dev results, config | `data/protocols/retrieval_eval_queries.jsonl` (36: 32 in-scope + 4 OOS; all `pending_second_member_review`); `src/triage/evaluation/retrieval_metrics.py` (204 lines) | `test_retrieval_metrics.py` (6 tests) incl. hand-calculated P/R/MRR, zero-division, schema/provenance, fake-embedder dev eval asserting ranges | PARTIAL | High | Real E5 retrieval run is unmeasured; labels need second reviewer; no reproducible evaluation CLI/artifact (only a pytest range assertion); `scripts/run_evaluation.py` is TODO |
| M3-07 | Pydantic tool arg schemas, allowlist, validation, timeouts, typed failures, audit hooks, DI, fake tools | `src/triage/agent/schemas.py` (275 lines), `tools.py` (560 lines): 8 `ToolName` values, `ToolRegistry`, `FunctionTool`, make_* wrappers | `test_tool_registry_enforces_allowlist_schema_timeout_and_redacted_audit`, malformed arg, model_construct re-validation tests | PASS | Low | Shared fakes belong in `tests/fakes.py` for cross-member use (coordinate) |
| M3-08 | Deterministic orchestrator: fixed flow/order, error handling, missing location, no eligible, tool failures, deterministic composition, compatibility, pending review; LLM must not decide facts | `src/triage/agent/orchestrator.py` (894 lines) implements `Orchestrator` protocol; LLM never chooses tools/facts; template summary only | 25 `test_agent.py` tests + 9 SQLite integration tests: order, audio, missing location, no eligible, tool failure, recompute, audit-before-save | PASS (offline with fakes) | Medium | See DEF-M3-001 in M3-10; add pre-check for non-RECEIVED cases; real M2/M4 wiring blocked (cross-member) |
| M3-09 | Optional LLM explanation, deterministic fallback, structured validation, citation validation, injection safety, malformed response handling | `src/triage/agent/prompts.py` (delimiter sanitization, `COMPOSITION_SYSTEM_PROMPT`), `LLMExplanation` schema; **product orchestrator deliberately never calls LLM**; prompts used only in M3-12 harness, where validation/citation checks are separate | `test_injected_llm_has_no_effect_and_template_is_always_used`, prompt delimiter tests, RAG-vs-LLM isolation test | PARTIAL | Medium | Ratify "LLM explanation disabled" as an approved design decision or implement a bounded optional explanation path with `LLMExplanation` validation, citation check, fallback, and failure tests |
| M3-10 | Safety rules SR-01..SR-21 each defined, implemented, tested; missing info safe; invalid/unavailable resources blocked; uncertain review; no auto dispatch; LLM cannot override | `src/triage/safety/rules.py` (2140 lines), `escalation.py`, `review.py`; rule map in `docs/14` section 12; SR-06 partial; SR-17/19 not end-to-end; **catalog checks fail-open when no catalog injected** (probe: busy ambulance + closed hospital recommended with `blocked=False`, flags empty) | 36 `test_safety.py` tests; integration tests use injected catalogs; no test covers missing catalogs | PARTIAL | Critical | Make resource-class rules fail closed when catalogs are absent (or load real catalogs in orchestrator), wire GuardedReviewRepository, close SR-06 gaps, update docs |
| M3-11 | M1 audit interface, events at stages, case ID, payload, failure events, review events, ordering, no secrets | `GuardedAuditRepository` wired in `TriageOrchestrator`/`ToolRegistry`; events emitted in contract order; redaction tested; integration tests use real SQLite (`tests/integration/test_audit_integration.py`, 9 tests) | 9 SQLite tests incl. per-append failure (text/audio), append-only, SR-19 check, guarded wrappers with API | PARTIAL | Medium | M1 default API (`EmergencyService._record_failure`, `update_transcript`, `update_fields`) and default `create_app` do not use `GuardedAuditRepository`; no single-transaction atomicity across audit/recommendation/case; wire through M1 with transactional helper |
| M3-12 | RAG vs LLM-only experiment: tasks, same conditions, same model, human rubric, raw judgments, agreement, groundedness/citation, actual results only | `src/triage/evaluation/rag_vs_llm_experiment.py` (981 lines); 15 dev tasks; `NOT_RUN` when no client; rejects fake/missing `used_real_model=True`; human rubric slots pending | 9 `test_agent_metrics.py` tests incl. `NOT_RUN`, secret non-leak, fake dry-run, product isolation; no real run | BLOCKED | High | After M2 LLM adapter + `.env` key: run dev experiment, collect human rubric scores, compute agreement, publish artifacts; currently no real results exist (honestly reported) |
| M3-13 | RAG/agent/safety/provenance/contract docs, test instructions, reproducibility, viva, accurate status | `docs/11_*`, `13_*`, `14_*` updated with explicit limitations; `docs/member3-viva-notes.md` detailed; `docs/project-status.md` updated | Documentation cross-check; README defects below | PARTIAL | Medium | Fix README malformed H1 + stale status table, update docs/14 SR-11/13 status, add runnable evaluation commands, complete real integration docs |

## 4. Rule-to-Code-to-Test Mapping (Independent Verification)

| Rule | Independent status | Code | Test(s) verified | Notes |
|---|---|---|---|---|
| SR-01 | COMPLETE (boundary caveats) | `rules.py:593-723`, `_evaluate_all` 1964-1974 | `test_sr01_input_limits_positive_and_negative`, validator test | Direct 3-arg `validate()` skips text/duration checks (documented); raw upload size/MIME lives in M1 API |
| SR-02 | COMPLETE | `rules.py:726-759` | `test_sr02_extraction_schema_positive_and_negative` | Revalidates `PatientFields` incl. `model_construct` |
| SR-03 | COMPLETE | `rules.py:762-782` | `test_sr03_age_bounds_positive_and_negative` | Rejects bool/out-of-range |
| SR-04 | COMPLETE | `rules.py:785-841`, escalation | `test_sr04_unknown_fields_preserved_positive_and_negative`, monotonicity test | Missing data escalates, never lowers |
| SR-05 | COMPLETE | `rules.py:844-898` | `test_sr05_location_node_positive_and_negative` | Blocks routing output without location; missing location not blocked but reviewed |
| SR-06 | **PARTIAL** | `rules.py:183-359`, 929-1135 | `test_sr06_field_conflicts_positive_and_negative`, structured/negation/uncertainty test | Structured contradictions and EN/BN/Banglish negation tested; probe shows `শ্বাস নিতে কষ্ট হচ্ছে।` and `শ্বাস নিতে কষ্ট হচ্ছে না।` both yield `unparsed_statement` (safe escalation, but breathing polarity not recognized); synonyms/idioms incomplete (documented) |
| SR-07 | COMPLETE | `rules.py:1143-1193` | `test_sr07_citations_positive_and_negative` | Verifies summary markers and verbatim chunks |
| SR-08 | COMPLETE | `rules.py:1196-1356` | `test_sr08_resource_and_route_grounding_positive_and_negative` | Fail-closed on missing `tool_ambulance`/`tool_hospitals`/`retrieved_chunks` when present; exact summary match |
| SR-09 | COMPLETE | `rules.py:1359-1393`, `prompts.py` | `test_sr09_untrusted_data_injection_positive_and_negative`, injection integration test | Injection flagged (`prompt_injection_detected`), never changes control flow/approval |
| SR-10 | COMPLETE | `rules.py:1396-1528` | `test_sr10_no_diagnosis_or_treatment_positive_and_negative` | Closed symptom/flag sets, template-only summary |
| SR-11 | **PARTIAL** | `rules.py:1536-1571` | `test_sr11_ambulance_availability_positive_and_negative` (with catalog only) | If `ambulance_catalog is None`, check passes even for busy/offline selection (probe confirmed) |
| SR-12 | COMPLETE | `rules.py:1574-1616` | `test_sr12_route_reachability_positive_and_negative` | |
| SR-13 | **PARTIAL** | `rules.py:1619-1667` | `test_sr13_hospital_eligibility_property_sweep` (with catalog only) | If `hospital_catalog is None`, ranked hospitals pass eligibility (probe confirmed closed hospital accepted) |
| SR-14 | COMPLETE | `rules.py:1670-1696` | `test_sr14_exclusion_reasons_positive_and_negative` | |
| SR-15 | **PARTIAL** | `rules.py:1699-1761` | `test_sr15_no_eligible_substitution_positive_and_negative` (with catalogs) | Catalog-independent substitution check only covers selected=None; unavailable-not-known cases pass when catalog None |
| SR-16 | COMPLETE | `rules.py:387-412`, 1764-1789 | `test_sr16_deterministic_required_facilities_positive_and_negative` | |
| SR-17 | **PARTIAL (end-to-end)** | `review.py:139-210`, 491-537; M1 `repository.py:1283-1407` | `test_sr17_and_sr18_review_gate_and_state_machine`, guarded API integration test | M3 guard not wired into default API; M1 repo enforces state/duplicate but not human-only reviewer |
| SR-18 | COMPLETE | `review.py:139-210`; M1 repo | Same tests + duplicate review test | |
| SR-19 | **PARTIAL (end-to-end)** | `review.py:213-371`, `GuardedAuditRepository` | `test_sr19_audit_completeness_ordering_and_redaction`, 9 SQLite integration tests | Orchestrator path redacted/ordered; M1 direct API/storage paths bypass Guarded wrapper; not single-transaction atomic |
| SR-20 | COMPLETE | `review.py:374-409` | `test_sr20_audit_append_only_positive_and_negative` | |
| SR-21 | COMPLETE | `rules.py:1797-1834`, orchestrator | `test_sr21_human_review_gate_positive_and_negative`, protocol enforcement test | Always `requires_review=True`, status never approved |

## 5. Key Defects and Evidence

### DEF-M3-001 (Critical) - SR-11/SR-13/SR-15 fail open without catalogs

Probe executed against current `origin/main`: `TriageOrchestrator` constructed without
`ambulance_catalog`/`hospital_catalog` (the default) with a fake ambulance service returning
`amb-busy` and a fake hospital service returning `hosp-closed`. Result:

```text
blocked False  flags []  rules ['SR-21']
Simulated ambulance: amb-busy (route cost 5.00 min)
Hospital ranking: 1) hosp-closed (Closed, 5.00 min)
```

Cause: `rules.py:1557` (`if ambulance_catalog is not None:`), `rules.py:1653`
(`if hospital_catalog is not None:`), `rules.py:1706`/`1719` guard catalog checks; when catalogs
are omitted, selection/ranking passes. The orchestrator defaults both catalogs to `None`
(`orchestrator.py:176-177`). `docs/14` line 214-216 marks SR-11/SR-13 "COMPLETE" and line 284-286
only says catalog-backed checks validate snapshots. This violates the module's own fail-closed
principle and the requirement that unavailable ambulances/ineligible hospitals cannot be
selected. Many orchestrator tests run without catalogs, so they do not exercise this path.

### DEF-M3-002 (High) - SR-06 breathing conflict detection gap for Bangla

Probe with extracted `consciousness=CONSCIOUS, breathing=NORMAL` and source text:

- `শ্বাস নিতে কষ্ট হচ্ছে।` -> `passed=True, flag=unparsed_statement` (no `field_conflict`)
- `শ্বাস নিতে কষ্ট হচ্ছে না।` -> `passed=True, flag=unparsed_statement`

Both escalate via `unparsed_statement` (safe), but the explicit breathing polarity is not
classified; synonym/negation coverage remains partial. `docs/14` honestly marks SR-06 PARTIAL.
Add clause patterns for `শ্বাস নিতে কষ্ট`, `শ্বাস নিতে কষ্ট হচ্ছে না`, `শ্বাস নিতে পারছে না`,
`শ্বাস নিচ্ছে না`, plus tests.

### DEF-M3-003 (Medium) - M3-09 optional LLM explanation not implemented in product

The code deliberately disables all LLM free text in `TriageOrchestrator`
(`orchestrator.py:201-204`, `260-285`) and records `llm_explanation_disabled`. This is a
defensible safety choice and is documented, but it means the M3-09 deliverable (optional LLM
configuration, structured response validation, citation validation, malformed-response fallback)
is not implemented in the product path. The prompt/schema exists and the experiment harness
validates LLM output offline. Either obtain explicit team approval to reclassify M3-09 as
"disabled by design" or implement the bounded optional path.

### DEF-M3-004 (High) - Retrieval evaluation is not a real measured evaluation

- `retrieval_eval_queries.jsonl`: 36 queries, all `pending_second_member_review`; 4 OOS.
- Metrics are implemented and hand-calculated tests pass; one pytest runs fake-embedder
  retrieval and asserts broad ranges (e.g. recall@5 between 0.85 and 1.0).
- Real `intfloat/multilingual-e5-base` scores are unmeasured (no cached weights in audit
  environment; docs acknowledge this).
- There is no CLI/reproducible artifact; `scripts/run_evaluation.py` is only `# TODO(owner)`.
- No human review of relevance labels has occurred.

### DEF-M3-005 (Blocked/High) - M3-12 real experiment not run

`run_rag_vs_llm_experiment` honestly returns `execution_status="NOT_RUN"` when no real client is
configured and rejects fake clients for `used_real_model=True` (verified by 9 tests). Human rubric
slots are all `pending_human_scoring`; no raw judgments/agreement exist. Blocked by Member 2's
missing `src/triage/llm/` adapter, missing `.env` provider key, and pending human scoring.

### DEF-M3-006 (Medium) - Protocol corpus is unapproved

All 6 documents are `approval_status="draft"` with `source_url=null`; default
`load_protocol_corpus(include_drafts=False)` returns zero docs and `validate_data.py` warns.
The documents are high quality synthetic educational notes with explicit non-clinical scope and
SHA-256 provenance, but no approved corpus exists for production indexing.

### DEF-M3-007 (Medium) - Orchestrator status pre-check / partial persistence

`process()` does not reject a case whose status is not `RECEIVED` before starting. With Member
1's SQLite repositories, a terminal/pending case either fails at `set_status(PROCESSING)` (if
not RECEIVED, that call is skipped) or fails later at `set_status(PENDING_REVIEW)` after
`recommendation_repo.save()` and audit events were already persisted
(`orchestrator.py:637-654`, `repository.py:404-439`, transitions at repository top). API paths
only call `process` on newly created RECEIVED cases, so this is not currently exploitable through
the HTTP API, but the orchestrator contract is not self-defending. Also `recompute()` on a
`RECEIVED` case leaves it `RECEIVED` (`transition_to_pending` false) after creating a
recommendation. Fix: validate current status at entry and require `PROCESSING -> PENDING_REVIEW`
or make recommendation+status transactional.

### DEF-M3-008 (Low/Medium) - Documentation contradictions and stale statements

- `README.md:1` is malformed: `# Multimodal Emergency Triage Agent## Member 3: Retrieval...`
  (no line break).
- `README.md:126` still says RAG/agent/safety **Planned** and line 130 says 178 tests, while
  Member 3 summary at top says implemented and actual suite is 280 tests.
- `docs/14` marks SR-11/SR-13 COMPLETE despite conditional catalogs (see DEF-M3-001).
- `docs/project-status.md:34` says integration tests 10, actual 13 (4 M1 + 9 M3).
- `docs/09`/`docs/10` remain `Planned` (M2-owned, but referenced by M3 docs).
- `docs/11` states 17 RAG/retrieval tests; actual 11 + 6 = 17 (correct).
- `scripts/run_evaluation.py` is a TODO stub.

## 6. Completion Score

Method: 13 subtasks from `docs/23_TEAM_MEMBER_3_GUIDE.md`; weights PASS=1.0, PARTIAL=0.5,
BLOCKED=0.25, FAIL=0, NOT VERIFIED=0; completion = sum/13.

| Task | Status | Weight |
|---|---|---:|
| M3-01 | PARTIAL | 0.50 |
| M3-02 | PASS | 1.00 |
| M3-03 | PASS (real model not run) | 1.00 |
| M3-04 | PASS | 1.00 |
| M3-05 | PASS | 1.00 |
| M3-06 | PARTIAL | 0.50 |
| M3-07 | PASS | 1.00 |
| M3-08 | PASS | 1.00 |
| M3-09 | PARTIAL | 0.50 |
| M3-10 | PARTIAL | 0.50 |
| M3-11 | PARTIAL | 0.50 |
| M3-12 | BLOCKED | 0.25 |
| M3-13 | PARTIAL | 0.50 |
| **Total** | | **9.25 / 13 = 71.2%** |

Fully verified task count: 6/13 = 46.2%. Strongest areas: RAG pipeline (chunker, embedder,
FAISS, retriever), tool registry, deterministic orchestrator, metrics/test discipline. Main gaps:
real-model measurement, resource-safety fail-open, end-to-end M1/M2/M4 wiring, optional LLM path.

## 7. Verified Claims vs Unverified / Contradicted Claims

Verified by execution:
- 280 offline tests pass; Member 3's 96 tests match docs.
- Ruff check/format pass; build_index works offline; protocol checksums load; 34 chunks.
- Orchestrator order, audit-before-save failure behavior, redaction, tool allowlist,
  model_construct revalidation, safety validator fail-closed on missing tool/chunk context.
- RAG vs LLM harness returns NOT_RUN and never leaks API keys; fake dry-run is clearly labelled.

Not verified / contradicted:
- Real E5 embedding/retrieval quality and out-of-scope separation: not run.
- Real-model RAG-vs-LLM experiment and human rubric/agreement: not run.
- SR-11/SR-13/SR-15 fail-open when catalogs absent; docs call them COMPLETE.
- SR-17/SR-19 not enforced end-to-end by default API/storage wiring (docs acknowledge).
- Fixed non-review status transitions in M1 repo do not check human-only reviewer identity.
- Member 2 LLM adapter absent (prerequisite for M3-12).
