# Verified Project Status

Last repository inspection: **2027-01-01** (branch `salman` synced to `main`
`fd488a8`; Python 3.12.7 `.venv`). This file replaces the stale 2026-12-27 status
snapshot. “Implemented” means present in code and covered by offline tests or a
verified execution. "Draft"/"pending" items are not claimed complete.

> Academic simulation only. No diagnosis, real dispatch, real patient data, or
> clinical validation. Every recommendation requires human review.

## 1. Current Verification Snapshot

| Check | Result |
|---|---|
| `PYTHONPATH=src pytest -q` | **604 passed**, 1 third-party Starlette/httpx deprecation warning |
| `ruff check .` | All checks passed |
| `mypy` | Success: no issues in 69 source files |
| `ruff format --check src/triage tests scripts` | 139 files formatted |
| `ruff format --check .` | Pre-existing unrelated baseline failure in `docs/member_2_task_left.md` |
| `scripts/validate_data.py --data-dir data` | Passed (36 nodes, 68 edges, 8 ambulances, 5 hospitals, 35 facilities, 6 protocol docs, 200 scenarios; 1 warning: no protocol documents marked approved) |
| `scripts/check_sensitive_files.py` | No blocking findings reported |
| Live local API/frontend smoke | Health `ok` / `index_loaded: true`; 8 ambulances, 5 hospitals, measured `dev-system` evaluation summary; Bangla text → `pending_review` with 4 citations, 5 hospital entries, A*/Dijkstra routes, selected `amb-001` |
| Audio path smoke | Deferred ASR: upload returns `pending_review` with `asr_failed`, all fields unknown, `transcript: null` |

`experiments/dev-system/metrics.json` is a local verified synthetic evaluation
artifact and is gitignored; measured values must always be reported with run id,
date, config and sample size.

## 2. Implemented Areas and Remaining Work

| Area | Current status | Repository evidence | Remaining work |
|---|---|---|---|
| Core contracts, enums, exceptions, settings | Implemented and tested | `src/triage/core/`, `src/triage/config/settings.py`; `tests/unit/test_contracts.py`, `test_settings.py`, `test_runtime_settings.py` | Team ratification of contract notes/open decisions; keep docs aligned |
| SQLite schema, repositories, audit, seeding | Implemented and tested | `src/triage/storage/` (`schema.sql`, `db.py`, `repository.py`, `audit.py`, `seed.py`); `scripts/seed_db.py`; storage/repository/audit tests | True single-transaction finalization across audit/recommendation/case persistence; optional case-list endpoint; auth before non-local exposure |
| FastAPI backend and default runtime | Implemented with real text runtime | `src/triage/api/`, `src/triage/bootstrap.py`; real default-app and frontend integration tests | Wire audio/ASR adapter; add case-list and road-node coordinate APIs if needed; enforce API auth for deployment |
| Synthetic fixtures/datasets | Present and validated | `data/graph/` (36 nodes, 68 edges, 8 ambulances, 5 hospitals, 35 facilities), `data/scenarios/` (200 scenarios), `data/audio/` (36 manifest entries), `data/protocols/` (6 docs) | Human review/freeze of scenarios, labels and protocol drafts; replace formant audio with intelligible synthetic speech if real ASR WER is required |
| Speech/ASR module | Implemented offline; runtime wiring deferred | `src/triage/speech/`; `tests/unit/test_asr.py`, `test_audio_dataset.py` | Pass `FasterWhisperAdapter` into default runtime; install/verify `faster-whisper` weights; real ASR WER on intelligible clips; audio integration tests |
| NLP extraction and LLM adapter | Implemented offline; regex baseline measured on dev split | `src/triage/nlp/`, `src/triage/llm/`; extraction/LLM tests | Configure real `LLM_*` provider/model/key; run LLM and hybrid extraction evaluation; document provider choice and costs |
| RAG / embeddings / FAISS | Implemented; default runtime uses deterministic `hash` embedder with SQLite chunk persistence | `src/triage/rag/`, `src/triage/rag/initializer.py`; `tests/unit/test_rag.py`, `test_protocol_index.py` | Install `sentence-transformers`, build/measure real multilingual-e5 index; calibrate out-of-scope similarity behavior; approve protocol corpus |
| Agent, tools, safety, review | Implemented and wired; guarded audit/review enforced by default API | `src/triage/agent/`, `src/triage/safety/`; agent/safety/audit tests | Ratify or implement optional LLM explanation (currently disabled by design); address SR-06 synonym/negation partial coverage if required; add true atomic finalization |
| Routing and resources | Implemented with fixture/service tests | `src/triage/routing/` (CSV/SQLite graph, admissibility-tested heuristic, Dijkstra, A*, comparator), `src/triage/resources/` (ambulance/hospital services) | Road-node coordinate API/real map if required; include routing metrics in formal report; optional NetworkX verification in CI |
| Frontend (`app/`) | Implemented six API-backed pages | `app/`; `tests/frontend/`, `tests/integration/test_real_frontend_flow.py` | Optional real map using coordinate API; case list backed by API endpoint if added; final manual QA/demo sign-off; auth-aware UI if API auth added |
| Evaluation | Implemented offline runner + dashboard consumption | `src/triage/evaluation/system_runner.py`, `scripts/run_evaluation.py --system`; evaluation tests | Complete remaining experiments (WER, clean/noisy, real LLM/hybrid, RAG-vs-LLM with human rubric); extend artifact config with commit/hardware/split hash; include all field/tool-call/audit metrics; preserve final measured artifacts per policy |
| Documentation | Core docs updated; several companions stale | `README.md`, `docs/15_BACKEND_API_DESIGN.md`, `docs/16_FRONTEND_DESIGN.md`, `app/README.md`, `docs/m4_backend_integration_plan.md` | Reconcile stale docs (`docs/12`, `docs/17`, `docs/19`, `docs/README.md`, historical audit reports), fix baseline markdown formatting, finalize team names/license |
| Deployment/security | Local runnable; no production hardening | `README.md`, `.env.example`, `app/README.md` | API authentication/authorization, HTTPS/reverse-proxy config, secret management, dependency/security audit; do not expose locally scoped API |

## 3. Important Current Boundaries

- **Audio/ASR is intentionally deferred.** The default runtime passes
  `asr_adapter=None`; audio cases record `asr_failed` and preserve all unknown fields
  rather than fabricating a transcript. The existing audio fixtures are synthetic
  formant waveforms, not intelligible speech; WER on them is not evidence of real
  ASR accuracy.
- **Default embedding backend is `hash`** for deterministic offline operation.
  `EMBEDDING_BACKEND=e5` requires `sentence-transformers` and model weights and has
  not been measured in this environment.
- **LLM extraction is inactive until configured.** Default `LLM_*` values are
  placeholders; extraction uses regex. Once a provider/model/key is provided,
  `HybridExtractor` activates and falls back to regex on provider failure.
- **Protocol corpus is draft.** All 6 protocol documents are
  `approval_status="draft"` with no external source URLs; `PROTOCOL_INCLUDE_DRAFTS=true`
  is required for local simulation indexing. Approved-only mode currently yields no
  sources until human approval.
- **Optional LLM explanation is disabled by design** in the product pipeline
  (deterministic template summaries only); this decision needs formal team
  ratification or a bounded implementation.
- **No API authentication is enforced** (`API_KEY` placeholder unused); local
  academic-simulation scope only.
- **Evaluation artifacts are gitignored** (`experiments/*`); the repository does
  not commit measured numbers. `docs/17_TESTING_AND_EVALUATION.md` still contains
  older counts/status and must be reconciled after final evaluation runs.

## 4. Who Is Responsible for What Remains

| Owner | Remaining focus |
|---|---|
| Member 1 (Backend/DB) | Transactional finalization, optional case-list/coordinate endpoints, API auth design, database/documentation reconciliation |
| Member 2 (ASR/NLP) | Real intelligible audio dataset/TTS, faster-whisper real-model run + WER, real LLM provider extraction/hybrid evaluation, dataset review/sign-off |
| Member 3 (RAG/Agent/Safety) | Protocol approval, real E5 retrieval verification/calibration, SR-06/optional-LLM decision, RAG-vs-LLM experiment with human rubric |
| Member 4 (Algorithms/UI/Eval) | Audio evaluation integration, remaining experiments/report, system artifact metadata, optional map/case-list UI, final QA/demo/viva |
| Whole team | Ratify interface/design decisions, review labels/protocols, run final held-out evaluation on frozen data, update stale docs, select license, deploy only with security review |

Detailed step-by-step instructions for every remaining item are in
[`PROJECT_TASK_README.md`](../PROJECT_TASK_README.md).
