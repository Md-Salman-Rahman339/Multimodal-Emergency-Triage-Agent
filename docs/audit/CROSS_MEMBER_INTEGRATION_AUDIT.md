# Cross-Member Integration Audit

Audit date: 2026-12-28
Scope: compatibility of Member 2 and Member 3 work with Member 1 contracts/backend/storage and
Member 4 interfaces, plus dependency and integration blockers.

## 1. Contract Compatibility Matrix

| Contract (owner) | Definition | Member 2 usage | Member 3 usage | Assessment |
|---|---|---|---|---|
| `PatientFields` (M1, `core/models.py`) | `extra="forbid"`, canonical 5 missing keys, auto-derived `missing_fields` | Not implemented yet; M2-03 only normalizes text | Imported from core in all agent/safety/retrieval/metrics code; never redefined | Compatible; M3 correctly reuses shared contract |
| `ExtractionResult` (M1) | `fields`, `raw_output`, `errors` | No extractor yet | `agent/schemas.py` accepts `ExtractionResult | PatientFields`; wrapper returns `result.fields` | Compatible; M2 must return this model |
| `TranscriptResult` (M1) | `text, language, language_probability, duration_sec, runtime_ms, model_name, segments, status, error` | No ASR yet | Used as tool output of `transcribe_audio`; fields copied into audit metadata |-Compatible data model; see ASR input-signature drift below |
| `RetrievedChunk` (M1) | IDs, title, source, section path, text, similarity, rank | n/a | Produced by `FAISSRetriever` from `ProtocolChunk`; consumed by orchestrator/safety | Compatible; verified by tests |
| `AmbulanceRecommendation` / `HospitalRecommendation` / `RouteResult` (M1) | validated route/path/cost rules | n/a | Accepted as tool outputs in `agent/tools.py`; validated by `core` Pydantic models | Compatible; M4 implementations absent |
| `RecommendationDraft` (M1) | `requires_human_review` must be true, disclaimer pinned | n/a | Composed only by `compose_template_summary`; flags/fields validated | Compatible; M3 always sets true |
| `SafetyResult` (M1) | `blocked` requires `requires_review`; flags/rule_ids | n/a | Returned by `DeterministicSafetyValidator` | Compatible; validator always requires review |
| `AuditEvent` (M1) | audit_id/case_id/seq/event_type/actor/payload/correlation_id | n/a | Emitted via `GuardedAuditRepository`; redacted payloads | Compatible; ordering via M1 SQLite seq |
| `OrchestrationResult` (M1) | status limited to pending_review/failed | n/a | `TriageOrchestrator.process/recompute` return pending_review | Compatible |
| `Orchestrator` protocol (M1, `core/protocols.py`) | `process(case)`, `recompute(case_id)` | n/a | Implemented by `TriageOrchestrator`; `test_orchestrator_matches_protocol...` | Compatible |
| `ASRService` protocol (INTERFACE_AGREEMENT §5) | `transcribe(audio: AudioInput, *, language, vad_filter)` | Not implemented; `AudioInput` not defined in `core` | `agent/schemas.py:158-164` defines `ASRAdapterProtocol.transcribe(audio_ref: str, *, language)`; orchestrator passes `case.audio_ref` path | **INCOMPATIBLE / drift (DEF-X-001)** |
| `Extractor` protocol | `extract(text) -> ExtractionResult` | Not implemented | `ExtractorProtocol.extract -> ExtractionResult | PatientFields`; accepts both | Compatible |
| `LLMClient` protocol | `complete_json(system, user, schema)` | Not implemented | `LLMClientProtocol` same signature in `agent/schemas.py`; used only in M3-12 harness | Compatible |
| `Retriever` protocol | `retrieve(query, top_k=4) -> list[RetrievedChunk]` | n/a | `FAISSRetriever` implements; orchestrator calls through tool | Compatible |
| `AmbulanceService` protocol | `recommend(origin_node_id)` | n/a | `AmbulanceServiceProtocol` same; tool calls it | Compatible |
| `HospitalService` protocol | `recommend(origin_node_id, required_facilities: frozenset)` | n/a | `HospitalServiceProtocol` same; orchestrator derives facilities deterministically | Compatible |
| `SafetyValidator` protocol | `validate(draft, retrieved_ids, tool_resource_ids)` | n/a | `DeterministicSafetyValidator.validate` implements; `validate_with_context` is additive | Compatible |
| `CaseRepository`/`AuditRepository` (M1) | `get/save_fields/set_status`; `append/list_for_case` | n/a | `CaseStoreProtocol`, `AuditStoreProtocol` mirror M1; `GuardedAuditRepository` wraps | Compatible structurally; default API wiring bypasses guards (DEF-X-002) |
| `RouteResult` etc. (M4 expected) | core models | n/a | `agent/schemas.py` protocols for M4; local fakes in tests only | Blocked: no M4 implementation |

## 2. Detailed Integration Findings

### 2.1 Contract drift: ASR input type (DEF-X-001)

- `docs/INTERFACE_AGREEMENT.md:309-317` defines
  `ASRService.transcribe(audio: AudioInput, ..., vad_filter=False)` and `preprocess_audio(...)
  -> AudioInput`.
- Member 3 `src/triage/agent/schemas.py:158-164` defines
  `ASRAdapterProtocol.transcribe(self, audio_ref: str, *, language: str | None = "bn")`.
- `TriageOrchestrator` passes `{"audio_ref": case.audio_ref, "language": "bn"}` (lines 708-711).
- Member 1 `EmergencyService.submit_audio` writes a temp file, passes its path in `audio_ref`,
  and deletes it in `finally` after orchestration (`src/triage/api/services.py:161-178`).
- `AudioInput` is not defined in `src/triage/core/`. Therefore a Member 2 implementation written
  to the agreement cannot be dropped into the orchestrator unchanged.
- Resolution: agree on one interface (recommended: `ASRService.transcribe(audio_ref: str, ...)`
  or a small `AudioInput` carrier with `audio_ref`/path/bytes and explicit cleanup ownership),
  update `INTERFACE_AGREEMENT.md`, the change log, and both M2/M3 tests.

### 2.2 Default API/storage bypasses Member 3 safety wrappers (DEF-X-002)

- `GuardedAuditRepository` is correctly wrapped around audit writes inside `TriageOrchestrator`
  and `ToolRegistry` (`orchestrator.py:186-191`, `tools.py:157-161`); verified by 9 SQLite
  integration tests when injected.
- `GuardedReviewRepository` is only used when explicitly injected in a test
  (`test_audit_integration.py:520-632`). Default `create_app` uses
  `SQLiteReviewRepository(settings.db_path)` (`src/triage/api/main.py:81`).
- M1's `SQLiteReviewRepository.record_decision` (`repository.py:1283-1407`) enforces
  `pending_review`, no existing review, and recommendation status, but does **not** reject
  automated reviewer identities (`"agent"`, `"system"`, `"bot"`). M3's `GuardedReviewRepository`
  / `validate_review_decision` do reject them. Thus the default HTTP API currently permits
  `POST /api/reviews/{case_id}/approve` with `{"reviewer": "agent"}` if status/recommendation
  preconditions hold.
- `EmergencyService.update_transcript`, `update_fields`, and `_record_failure` append directly
  to the raw `SQLiteAuditRepository` (`services.py:208-331`), bypassing M3's redaction; currently
  their payloads are safe metadata, but `_record_failure` also catches and logs audit write
  failures instead of failing closed (`services.py:238-242`). The audit-before-persist order for
  orchestrator events is tested; true single-transaction atomicity across `audit_logs`,
  `recommendations`, and `emergency_cases` is not implemented because M1 repositories commit
  separately.
- `create_app` type annotations require concrete `SQLiteReviewRepository`/`SQLiteAuditRepository`;
  injecting M3 wrappers needs `cast(...)` (as the integration test does), indicating type-level
  contract friction.

### 2.3 Member 4 dependencies are entirely unimplemented

- `src/triage/routing/__init__.py` and `src/triage/resources/__init__.py` are placeholders; no
  A*, Dijkstra, ambulance service, hospital service, or `RouteResult` producer exists.
- `data/graph/*` synthetic fixtures (36 nodes, 68 edges, 8 ambulances, 5 hospitals, aliases) were
  added by Member 3's `815515a` commit, validated by 6 `test_t1_fixtures.py` tests, and are
  suitable to seed M4/M1. This is an ownership boundary overlap: M3 authored M4-visible fixtures
  but no M4 code.
- M3's orchestrator and safety tests inject local fake M4 services; the real end-to-end pipeline
  (text/audio -> API -> orchestrator -> retrieval -> deterministic routing/resources -> safety ->
  approval) is therefore **not runnable** today. This is the largest integration blocker outside
  Member 2's missing modules.
- M3's `derive_required_facilities` (in `safety/rules.py:387-412`) and `data/graph` facility keys
  (`er_basic`, `cardiac_care`, `ventilator`, `trauma`, `burn_unit`, `pediatric`) must be used by
  M4's hospital service and tested against the same fixtures.
- M3's catalog-backed SR-11/13/15 checks rely on `AmbulanceInfo`/`HospitalInfo` snapshots. M1 has
  `SQLiteAmbulanceRepository`/`SQLiteHospitalRepository`; a real wiring must construct catalogs
  (or make the checks require catalogs) to close DEF-M3-001.

### 2.4 Member 2 gaps blocking Member 3 and Member 4

- No `src/triage/llm/` adapter: `rag_vs_llm_experiment.check_real_llm_readiness` explicitly
  detects this and returns not-ready; M3-12 cannot run with a real model.
- No extractor: `TriageOrchestrator` cannot be used with a real M2 extractor; `FakeExtractor`
  returns fixed fields, so M3's end-to-end tests do not exercise normalization or extraction.
- No ASR: audio path only uses local fakes.
- M2-03 normalization is not imported by M3's location-alias resolver or SR-06 text matching; M3
  uses its own lowercase/collapse logic (`orchestrator.py:125-131`) and regex patterns. Merging
  and wiring normalization would give consistent Bangla digit/Unicode handling.
- No M2 metrics: M4 evaluation runner cannot compute WER or extraction P/R/F1/fabricated rate.

### 2.5 Duplication, imports, null semantics, and test isolation

- No incompatible duplicate Pydantic contracts found. M3 defines transport/tool wrapper models
  local to `agent/schemas.py` and imports all shared domain models from `core/models.py`.
- No circular imports: full suite imports all modules successfully.
- No enum incompatibilities: all use `core/enums.py`.
- Null semantics consistent: `None`/`unknown`/`[]`; `PatientFields.missing_fields` derived and
  validated by core. M3's safety re-validates `missing_fields`.
- Function signatures: compatible with INTERFACE_AGREEMENT except ASR input noted above. The
  older `docs/18_INTEGRATION_GUIDE.md` shows an optional second `AmbulanceService.recommend`
  parameter not present in the agreement or M3 protocol; agreement is authoritative and M3 follows it.
- No hidden network dependencies in default tests: 280 tests pass offline with
  `HashFakeEmbedder` and local fakes; `E5Embedder` is lazy. `scripts/build_index.py` default
  (without `--use-fake-embedder`) will attempt to load/download `intfloat/multilingual-e5-base`.
- Orchestrator has no direct database imports (only repository protocols) — satisfies the
  dependency rule.
- M1 API default app uses `_UnavailableOrchestrator` returning 503 until real wiring; expected
  pre-integration state.

## 3. Dependency / Integration Matrix and Blockers

| Interface / dependency | Provider | Status | Consumer | Blocker? |
|---|---|---|---|---|
| Core contracts/enums/settings | M1 | Present, tested | M2, M3, M4 | No |
| SQLite repositories + audit | M1 | Present, tested with fakes | M3 orchestrator | No, but Guarded wrappers not default-wired |
| API `create_app` + routes | M1 | Present with fakes/temp DB; default pipeline 503 | M3 orchestrator injection | Partial: needs real orchestrator + wrappers wired |
| `AudioInput` + ASR adapter | M2 | Missing (`speech/` placeholder); signature diverges | M3 audio tool, M1 API | **Yes (critical)** |
| Extractor (regex/LLM/hybrid) | M2 | Missing (`nlp/` placeholder except unmerged normalize) | M3 orchestrator | **Yes (critical)** |
| LLM client/provider | M2 | Missing (`llm/` placeholder) | M3 experiment, M4 eval | **Yes (high)** |
| Normalization | M2 | Implemented on unmerged branch | M2 extractor, M3 text rules | **Yes (process)** |
| Protocol corpus | M3 | 6 synthetic drafts, checksums verified; unapproved | M3 retriever | Yes for approved-only index (Medium) |
| RAG retriever/index | M3 | Implemented offline; real E5 unverified | M3 orchestrator | Partial (real-model eval) |
| Agent tool registry/orchestrator | M3 | Implemented offline; passes real SQLite tests with fakes | M1 API | Partial (fakes/no M4/M2) |
| Safety rules + escalation | M3 | Mostly implemented; SR-06 partial; catalog fail-open; SR-17/19 end-to-end pending | M3 orchestrator, M1 API | **Yes (critical fail-open)** |
| Audit wrappers | M3 | Implemented, tested when injected | M1 storage/API | Yes: default wiring pending |
| Routing/resources (A*, Dijkstra, services) | M4 | **Missing (placeholders)**; fixtures exist | M3 orchestrator | **Yes (critical)** |
| Evaluation runner CLI | M4 | `scripts/run_evaluation.py` TODO | M2/M3 metrics | Yes (high) |
| M2 metric modules | M2 | Missing | M4 runner | Yes (high) |
| Shared fakes (`FakeASRService`, `FakeLLMClient`, etc.) | M2/M4 | Absent in `tests/fakes.py` | M1/M3/M4 integration tests | Yes (medium/high) |

## 4. Integration Blockers Ranked

1. No Member 2 extraction stack and no Member 2 ASR stack; plus ASR input contract drift
   (DEF-X-001). Blocks real end-to-end text/audio flows and M3-12.
2. Member 3 resource safety rules fail open without catalogs (DEF-M3-001); no M4 implementation
   or real catalog wiring exists to supply them.
3. M1 default API bypasses human-only review guard and redacted audit wrapper; non-atomic
   audit/recommendation/case persistence (DEF-X-002).
4. Member 4 routing/resources absent, so orchestrator runs only with test fakes.
5. Member 2 normalization branch unmerged; `salman` branch stale — work is not on the assumed
   integration branch.
