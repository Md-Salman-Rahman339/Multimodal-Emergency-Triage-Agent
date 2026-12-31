# Verified Project Status

Status is based on repository contents inspected for this documentation pass. A
dependency declaration, package directory, or plan is not evidence that a feature
works. "Implemented" is reserved for behavior present in code and verified by a test
or execution (the Stage 1 `visual-mvp/` is a working prototype; its evaluation values
are illustrative and not measured results); otherwise use "Scaffolded" or "Planned".

| Area | Status | Repository evidence | Next action |
|---|---|---|---|
| Project metadata and package layout | Scaffolded | `pyproject.toml`; `src/triage/` package directories | Agree on contract boundaries and package conventions |
| Full development guideline | Written | `docs/01_*` through `docs/24_*`, `docs/README.md`, companion docs | Ratify Interface Agreement; assign GitHub handles |
| Architecture documentation | Documented design | `docs/03_SYSTEM_ARCHITECTURE.md` and diagrams | Review contracts with all module owners |
| Stage 1 visual MVP | Implemented prototype | `visual-mvp/` six Streamlit pages + utils + CSV fixtures; deployed on Streamlit Community Cloud | Keep as standalone demo; label illustrative evaluation as non-measured |
| Synthetic text dataset | Planned | `data/scenarios/` README only; no full-system scenario files | Build deterministic generator and held-out split |
| Synthetic audio | Planned | `data/audio/` contains only `.gitkeep`; audio is ignored | Decide synthetic audio provenance and manifest before samples |
| Road graph/resources/protocol corpus | Protocol corpus drafted (M3); graph/resources separate | Protocol corpus (M3): 6 synthetic draft Markdown docs + `provenance.json` (`approval_status="draft"`, `source_url=null`, LF SHA-256 checksums) + 36 dev retrieval queries & 15 Experiment 1 dev tasks (`pending_second_member_review`) | Obtain team/supervisor review & approval for protocol drafts and dev labels |
| Dataset validation script | Implemented and unit-tested | `scripts/validate_data.py`; `tests/unit/test_validate_data.py` | Run on delivered fixtures; confirm documented formats (OD-07) with M2/M3/M4 |
| Speech recognition (`src/triage/`) | Planned | `src/triage/speech/__init__.py`; faster-whisper declared | Implement injected adapter and offline tests |
| Information extraction | Planned | `src/triage/nlp/__init__.py`; no extractor/tests | Define Pydantic fields, regex baseline, null behavior |
| Core data contracts | Implemented and unit-tested | `src/triage/core/enums.py`, `models.py`, `exceptions.py`, `__init__.py`; `tests/unit/test_contracts.py` | Team review/ratification of contract additions; proceed to storage/API |
| Application settings | Implemented and unit-tested | `src/triage/config/settings.py`; `tests/unit/test_settings.py`; `.env.example` defaults | Confirm setting names/bounds with team (OD-04); keep `.env` untracked |
| RAG / embeddings / FAISS | Implemented and offline-tested (M3) | `src/triage/rag/` (`chunker.py`, `embedder.py`, `faiss_store.py`, `retriever.py`), `scripts/build_index.py`, `src/triage/evaluation/retrieval_metrics.py`; 17 offline tests (`test_rag.py`, `test_retrieval_metrics.py`) with `HashFakeEmbedder` | Run real `intfloat/multilingual-e5-base` dev check once weights are cached; note cosine scores do not reliably separate out-of-scope queries on this small corpus |
| A* | Planned | `src/triage/routing/__init__.py` only | Implement heap-based A* and admissibility tests |
| Dijkstra | Planned | `src/triage/routing/__init__.py` only | Implement baseline and compare with NetworkX |
| Ambulance/hospital selection | Planned | `src/triage/resources/__init__.py` only | Implement filter-first deterministic selection |
| Agent/tool orchestration | Implemented and offline-tested (M3) | `src/triage/agent/` (`schemas.py`, `tools.py`, `prompts.py`, `orchestrator.py`); `TriageOrchestrator` implements `Orchestrator` with 8 allowlisted tools, full Pydantic/`model_construct` re-validation, `GuardedAuditRepository`, and template-only summaries (LLM free text disabled); 25 unit tests (`test_agent.py`) + 6 integration tests (`test_audit_integration.py`) | Wire real M2/M4 adapters when delivered; keep LLM free text disabled in product drafts |
| Safety rules | Partially complete (M3); M1 storage/API wiring pending | `src/triage/safety/` (`rules.py`, `escalation.py`, `review.py`); `SR-01`..`SR-21` predicates, closed symptom/flag sets, monotonic escalation, `GuardedReviewRepository`, `GuardedAuditRepository`; 36 unit tests (`test_safety.py`) + 6 integration tests (`test_audit_integration.py`) | **SR-06 is PARTIAL** (synonym/negation matching incomplete; unrecognized/uncertain statements force escalation); **SR-17 & SR-19 not enforced end-to-end** until M1 wires helpers in `src/triage/storage/` & `src/triage/api/` |
| FastAPI backend | Implemented and tested with fakes | `src/triage/api/main.py`, `deps.py`, `errors.py`, `schemas.py`, `services.py`, `routes/*`; `tests/api/`; `tests/integration/test_workflow.py` | Integrate real M2/M3/M4 adapters via `create_app`; enforce auth before any non-local exposure |
| SQLite schema, database helpers and seeding | Implemented and unit-tested | `src/triage/storage/schema.sql`, `db.py`; `scripts/seed_db.py`; `tests/unit/test_storage.py` | Deliver real synthetic fixtures from M2/M3/M4; run seed against them |
| SQLite repositories and audit write layer | Implemented and unit-tested | `src/triage/storage/repository.py`, `audit.py`; `tests/unit/test_repository.py`, `test_audit.py` | Exposed through API routes; integrate real orchestrator/resources and fixtures |
| Full Streamlit dashboard (`app/`) | Planned | `app/app.py` placeholder; UI dependencies optional | Implement six pages with empty/error states calling API |
| Evaluation harness | M3 retrieval/agent metrics & Experiment 1 harness implemented (offline); full-system runner planned | M3: `src/triage/evaluation/retrieval_metrics.py`, `agent_metrics.py`, `rag_vs_llm_experiment.py`; 15 dev-only tasks (`rag_vs_llm_dev_tasks.jsonl`); 9 tests (`test_agent_metrics.py`); `scripts/run_evaluation.py` remains TODO | Real-model Experiment 1 results are **NOT RUN** (needs M2 `src/triage/llm/` adapter + `.env` API key + human rubric scoring); full-system runner pending |
| Tests | Unit, API, integration and evaluation coverage (fakes/temp DB) | Measured 2026-12-27 (Python 3.11.9): `tests/unit/` (11 files, 223 tests), `tests/api/` (6 files, 29 tests), `tests/integration/` (2 files, 10 tests), `tests/evaluation/` (2 files, 15 tests) — **277 tests passing offline** (including 93 Member 3 tests) | Add real-adapter integration, Streamlit/E2E and real-model evaluation runs when M2/M4 adapters and credentials exist |
| Deployment | Local workflow planned; Stage 1 visual demo deployed | `docs/19_DEPLOYMENT_GUIDE.md`; visual-mvp README | Document full runnable commands after entry points exist |
| License | Not selected | No `LICENSE` file present in inventory | Select a license with project/University approval before distribution |

## Documentation Pass Notes

- Added 24 numbered guideline documents, index, interface agreement, Git workflow,
  learning resources, glossary, and rewrote `README.md` with the four-member plan.
- Updated the member distribution to the four **role-based** work packages (Member 1
  backend/DB/architecture, Member 2 ASR/NLP, Member 3 RAG/agent/safety, Member 4
  algorithms/UI/evaluation). The earlier `docs/TEAM_GUIDE.md` A-D role labels and
  `.github/CODEOWNERS` provisional maintainer must be aligned by the team; names,
  student IDs, and GitHub handles remain placeholders.
- **Security cleanup:** the previous `app/utils/session.py` contained unrelated code
  that queried a public Ethereum API and executed downloaded JavaScript through
  `subprocess`, and `app/app.py` imported it. Both were replaced with safe
  placeholders in this branch. Do not restore that version from Git history.
- `visual-mvp/utils/evaluation.py` remains illustrative demo data, not measured
  evaluation results. The full-system evaluation harness is not implemented.

## Current Verification Boundary

`pyproject.toml` declares Python `>=3.10,<3.13`, application dependencies, optional
UI/evaluation groups, and Ruff/MyPy/pytest configuration. These declarations do not
confirm successful installation of the full dependency set, model availability,
external provider selection, API behavior, dataset presence, or benchmark results.

Current verified scope: shared contracts, settings, SQLite schema/helpers/seed,
repositories/audit, synthetic dataset validation, FastAPI backend routes/error
envelope/security and end-to-end backend workflow tests pass offline in a Python
3.12.7 environment with minimal dependencies (`pytest`: 178 passed; `ruff check`,
`ruff format --check` and strict `mypy` pass). API and integration tests use
`FakeOrchestrator` and temporary SQLite; real M2/M3/M4 adapters, real fixtures,
Streamlit/E2E and measured evaluation are not yet verified. The default
module-level API app returns safe 503 responses for pipeline routes until a real
orchestrator is injected. Validation was tested with temporary synthetic fixtures;
the real `data/` directories still contain placeholders so validation reports
missing fixtures as expected.

## Member 3 Verified Status & Known Limitations (M3-01 to M3-13)

Verified **2026-12-27** on **Python 3.11.9** (`feat/member3`): Member 3's modules
(`src/triage/rag/`, `src/triage/agent/`, `src/triage/safety/`,
`src/triage/evaluation/retrieval_metrics.py`, `agent_metrics.py`,
`rag_vs_llm_experiment.py`, `scripts/build_index.py`, and `data/protocols/`) are
implemented and verified offline by **96 Member 3 tests**
(`tests/unit/test_rag.py`: 11, `tests/evaluation/test_retrieval_metrics.py`: 6,
`tests/unit/test_agent.py`: 25, `tests/unit/test_safety.py`: 36,
`tests/integration/test_audit_integration.py`: 9,
`tests/evaluation/test_agent_metrics.py`: 9; full offline suite measured 2026-12-27:
**280 tests passing**, `ruff check`, `ruff format --check`, `mypy`, and
`scripts/check_sensitive_files.py` passing).

Explicit limitations verified against the current code (2026-12-27):

- **SR-06 is `PARTIAL`:** deterministic structured contradiction checks work, but
  synonym/negation-based free-text conflict detection cannot cover all phrases or
  idioms; unrecognized or uncertain statements emit `unparsed_statement` /
  `uncertain_statement` and force human escalation without lowering priority.
- **SR-17 and SR-19 are not enforced end-to-end:** Member 3 provides
  `GuardedReviewRepository` (for injection; not wired into `TriageOrchestrator`,
  `ToolRegistry`, `EmergencyService`, or default FastAPI review routes) and wires
  `GuardedAuditRepository` into `TriageOrchestrator` and `ToolRegistry`. Member 1's
  direct `SQLiteReviewRepository.record_decision` (`src/triage/storage/repository.py`),
  `append_audit_event` (`src/triage/storage/audit.py`), and
  `EmergencyService._record_failure` (`src/triage/api/services.py`) bypass these
  helpers until Member 1 updates them. In addition, `TriageOrchestrator` now emits
  `asr_completed`, `fields_extracted`, and `recommendation_created` before
  persisting case/recommendation mutations so a failed audit write cannot leave an
  unaudited recommendation or `pending_review` state, but true single-transaction
  atomicity across `audit_logs`, `recommendations`, and `emergency_cases` requires
  a combined transactional helper in Member 1's `src/triage/storage/repository.py`.
- **LLM free text is disabled in the product pipeline:** `TriageOrchestrator` always
  builds summaries exclusively with `compose_template_summary`, even if `llm_client`
  or `allow_llm_explanation=True` is passed (recording `llm_explanation_disabled`
  when `allow_llm_explanation=True`).
- **Cosine scores do not reliably separate out-of-scope queries:** real
  `intfloat/multilingual-e5-base` out-of-scope scores are **unmeasured** (attempted
  2026-12-27 offline without cached weights). Measured offline
  `HashFakeEmbedder(dim=128)` top-1 scores (2026-12-27, 36 dev queries — fake
  embedder, not E5) are `0.106–0.596` (in-scope) vs `0.173–0.226` (out-of-scope),
  showing overlap; `FAISSRetriever` defaults to `min_similarity=None` and reports
  out-of-scope scores separately in `evaluate_retrieval`.
- **Real-model RAG vs LLM results are `NOT RUN`:** Member 2's `src/triage/llm/`
  provider adapter is a placeholder and no `.env` API key is configured; offline
  harness tests use `FakeExperimentLLMClient` (`FAKE_DRY_RUN`) and reject
  `used_real_model=True` for fake/missing clients.
- **Protocols and dev labels still need human review:** all 6 protocol documents
  have `approval_status="draft"` (`source_url=null`), all 36 retrieval dev queries
  and 15 Experiment 1 dev tasks have `review_status="pending_second_member_review"`,
  and human rubric scores remain `pending_human_scoring`.

## Recommended First Implementation Task

1. Team review/ratification of `docs/INTERFACE_AGREEMENT.md` and final confirmation
   of open decisions OD-01..OD-09 (OD-01 audio ownership and OD-02 naming/signature
   drift remain critical; OD-03/05/07/09 have provisional M1-04 resolutions).
2. M2/M3/M4 deliver real adapters, fixtures and dashboard; inject the real
   orchestrator/resources into `create_app`, run `validate_data.py`/`seed_db.py`
   and verified end-to-end tests, then measure evaluation experiments.
3. Review merge of `salman` into `main` (pending explicit maintainer confirmation).

## Member 2 Verified Status (M2-01 to M2-13, 2026-12-31)

Implemented and verified offline on branch `salman` (commit history and full details
in `docs/member_2_readme.md`):

- **M2-01 Text dataset:** 200 synthetic scenarios, 7 categories, Bangla/Banglish/
  English, spelling variants, negation/uncertainty, incomplete/ambiguous/contradictory
  families, gold labels, family-isolated dev/validation/test splits (138/30/32),
  hashes in `data/scenarios/splits.json`, `REVIEW.md`; `validate_data.py` passes.
- **M2-02 Audio dataset:** 36 tracked manifest entries, clean/noisy conditions, 16 kHz
  mono WAV generation parameters; WAV binaries gitignored. **Limitation:** generator
  uses deterministic speech-like formant waveforms (no offline Bangla TTS available),
  documented honestly in `data/audio/README.md`; not intelligible speech.
- **M2-03 Normalization:** existing implementation preserved (23 tests passing).
- **M2-04 Regex extractor:** multilingual keyword maps, negation-first matching,
  location aliases, age/consciousness/breathing/symptom extraction, conflict errors;
  required examples verified (`He fell down.`, `not unconscious`, Bangla unknown age,
  negated breathing difficulty).
- **M2-05/06/07 LLM + hybrid:** provider-neutral protocol, typed errors, HTTPX
  OpenAI-compatible adapter (mocked transport tests), prompt-injection delimiters,
  Pydantic validation/extra-key rejection, source-grounded LLM extraction, hybrid
  conservative precedence and deterministic fallback.
- **M2-08/09 ASR:** audio validation/decoding/mono/16 kHz/float32; lazy cached
  faster-whisper adapter with mocked-model tests. **Real faster-whisper model not
  run** (no weights installed/downloaded).
- **M2-10/11 Metrics:** JiWER normalized WER (per-clip/aggregate/language/condition),
  extraction precision/recall/F1, exact match, missing-field accuracy,
  fabricated-value rate; hand-calculated tests pass.
- **M2-12/13 Docs/integration:** measured regex baseline on synthetic splits
  (dev exact 0.638, symptom F1 0.929, fabricated rate 0.051; see docs/10 section 11),
  offline integration tests with `TriageOrchestrator`, shared fakes, reproducible
  `scripts/run_evaluation.py`. LLM/hybrid accuracy and real ASR WER are **not yet
  measured** with real providers/models.
- Full offline suite measured 2026-12-31: **395 tests passed**, `ruff check` pass,
  `ruff format --check` pass, strict `mypy` pass (57 source files), `validate_data.py`
  pass, audio manifest validation pass.
