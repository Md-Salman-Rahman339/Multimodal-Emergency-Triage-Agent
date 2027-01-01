# Project Task README - Full Project Remaining Tasks and Step-by-Step Guide

> **Academic simulation only.** No real emergencies, diagnosis, treatment, dispatch,
> or real patient data. Every recommendation requires human review. Do not invent
> metrics, commit secrets/model weights, or force-push.

Last full repository inspection: **2027-01-01** (branch `salman` synced to `main`
`fd488a8`). Current verified test baseline: **604 passed** offline, `ruff check .`
pass, `mypy` pass (69 source files), source/test formatting pass, `validate_data.py`
pass (1 expected warning: protocol documents are drafts), local live API/frontend
smoke pass.

Related documents:
- [docs/project-status.md](docs/project-status.md) - current area-by-area status.
- [docs/15_BACKEND_API_DESIGN.md](docs/15_BACKEND_API_DESIGN.md) - implemented API/runtime.
- [docs/16_FRONTEND_DESIGN.md](docs/16_FRONTEND_DESIGN.md) - implemented frontend.
- [docs/m4_backend_integration_plan.md](docs/m4_backend_integration_plan.md) - backend/database integration record.
- [docs/17_TESTING_AND_EVALUATION.md](docs/17_TESTING_AND_EVALUATION.md) - metrics/experiment definitions (status/counts need update).
- [docs/member_2_task_left.md](docs/member_2_task_left.md) - Member 2 remaining real-model/data items.

## 1. What Is Already Implemented (Do Not Rebuild)

| Area | Implemented evidence |
|---|---|
| Core/config/storage | Contracts/enums/exceptions; validated settings; SQLite schema, repositories, audit, seed module (`src/triage/storage/seed.py`), guarded audit/review wrappers |
| API/default runtime | FastAPI routes, error envelope, correlation IDs; `triage.bootstrap.build_default_application` seeds fixtures, loads SQLite graph/resources/protocol chunks, wires real `TriageOrchestrator`; persisted citations/hospital entries/routes; guarded review/audit by default |
| Extraction/LLM | Bangla/Banglish normalization; regex extractor; optional OpenAI-compatible HTTPX LLM adapter; hybrid extractor with deterministic fallback; prompts/injection defenses |
| RAG | Deterministic chunker; multilingual-e5 adapter; offline `HashFakeEmbedder`; FAISS IndexFlatIP store/retriever; protocol index initializer with SQLite chunk persistence |
| Agent/safety | Allowlisted tool registry; bounded orchestrator; SR-01..SR-21 deterministic safety; escalation; human-only review gate; redacted fail-closed audit |
| Routing/resources | CSV/SQLite graph with validation; admissible haversine heuristic; deterministic Dijkstra/A*; A*-vs-Dijkstra comparator; ambulance filter/select; hospital eligibility/ranking with explicit exclusions |
| Frontend | Six API-backed Streamlit pages, HTTPX client, shared components, review controls, session/query state, measured-only evaluation dashboard, age nullable input fix |
| Evaluation | M2 extraction/WER metrics; retrieval/agent metrics; `scripts/run_evaluation.py --system` offline system runner writing `experiments/<run>/metrics.json`; API + frontend consumption tested |
| Data/fixtures | 36 nodes, 68 edges, 8 ambulances, 5 hospitals, 35 facilities, 6 draft protocol docs, 200 scenarios, 36 synthetic audio manifest entries, 36 retrieval dev queries, 15 experiment dev tasks |
| Tests | 604 passed offline (unit/API/integration/frontend/evaluation) |

## 2. Remaining Tasks for Full Project Completion

Priorities: **P0 = required for full project**, **P1 = important hardening/usability**,
**P2 = polish/documentation**.

### P0-1 - Wire Audio/ASR Runtime and Real Audio Evaluation (deferred earlier)

Current gap:
- `src/triage/speech/` (`preprocess_audio`, `FasterWhisperAdapter`) is implemented
  offline, but `triage.bootstrap.build_runtime` passes `asr_adapter=None`.
- Default audio upload returns `pending_review` with `asr_failed`, all fields unknown,
  `transcript: null`. This is safe but not full audio functionality.
- `data/audio/clips/*.wav` are deterministic formant waveforms (not intelligible
  speech); real ASR WER requires intelligible TTS or approved recorded clips.
- `faster-whisper`/model weights have not been installed/run; `soundfile` may be
  needed by the adapter.

Steps:
1. Decide the ASR input contract: keep current `ASRAdapterProtocol.transcribe(audio_ref: str, language=...)` and document it in `docs/INTERFACE_AGREEMENT.md` (update stale `AudioInput` signature text).
2. Install optional audio dependencies in `.venv`:
   ```powershell
   .venv\Scripts\python.exe -m pip install faster-whisper soundfile
   .venv\Scripts\python.exe -c "import faster_whisper; print(faster_whisper.__version__)"
   ```
3. Wire ASR in `src/triage/bootstrap.py` inside `build_runtime`:
   - Instantiate `FasterWhisperAdapter(model_size=settings.whisper_model_size, ...)` lazily (do not load model at import time).
   - Pass it as `asr_adapter=...` to `TriageOrchestrator`.
   - Add a setting such as `ENABLE_ASR` (default false if weights unavailable) or treat unavailable adapter as safe `asr_failed`; document behavior.
   - Keep temp-file deletion ownership in `EmergencyService.submit_audio` (transcription runs during `orchestrator.process`).
4. Add offline integration tests using `FakeASRService`/fake adapter through the default API: audio upload → `asr_completed` audit → transcript stored → extraction → pending review.
5. Replace formant clips with intelligible synthetic speech (approved TTS or student-recorded synthetic sentences), or clearly keep them as plumbing-only fixtures. Update `data/audio/manifest.jsonl`, `REVIEW.md`, validation, and do not claim WER on formant audio as real ASR accuracy.
6. Once clips are intelligible, run real adapter verification and WER:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe scripts\run_evaluation.py --manifest data/audio/manifest.jsonl --transcribe-model base --out experiments/m2_wer_base.json
   ```
   Record model size, device, compute type, clip set, date, and config; keep weights/cache out of Git.
7. Extend `system_runner.py` to include WER metrics from a recorded hypotheses/artifact output, so the Evaluation Dashboard stops showing WER as "Not yet measured".

Acceptance criteria:
- Default app audio upload with fake adapter passes end-to-end integration test; with configured real adapter, returns transcript and ASR metadata; without adapter/weights, safe `asr_failed` behavior and tests remain.
- Measured WER artifact/report exists with model/config/n and is not fabricated.

### P0-2 - LLM Provider Configuration and Real Extraction/Hybrid Evaluation

Current gap:
- `LLM_*` values in `.env.example` are placeholders; default extraction is regex only.
- `HybridExtractor` and OpenAI-compatible HTTPX adapter are implemented and mock-tested, but no real provider call/hybrid evaluation has run.
- Optional LLM explanation is deliberately disabled in product composition; `ALLOW_LLM_EXPLANATION=true` only adds a flag.

Steps:
1. Choose provider (OpenAI-compatible endpoint), model, base URL, and keep key only in local `.env` (`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`). Never commit `.env`.
2. Verify `create_llm_client(settings)` with a minimal mocked-config test/real smoke call.
3. Run an end-to-end API smoke with real LLM configured: regex + hybrid extraction, fallback behavior on provider failure, prompt-injection cases, audit redaction.
4. Evaluate on frozen dev/validation data:
   - regex baseline vs LLM vs hybrid extraction (precision/recall/F1/exact/fabricated/missing fields),
   - save reproducible artifacts under `experiments/` with config/model/sample size/date/commit.
5. Decide and document optional LLM explanation: either ratify "disabled in product" with rationale, or implement bounded `LLMExplanation` with citation-subset verification and deterministic fallback.
6. Record costs/latency and limitations honestly in `docs/10_NLP_EXTRACTION.md`.

Acceptance criteria:
- Real provider smoke test documented; no secrets in repo; hybrid fallback verified; measured comparison report exists for dev (and held-out only after freeze).

### P0-3 - Protocol Corpus and Human Label Review/Sign-Off

Current gap:
- All 6 protocol docs are `approval_status="draft"`, `source_url=null`.
- 36 retrieval eval queries and 15 RAG-vs-LLM dev tasks are `pending_second_member_review`.
- Scenario dataset `REVIEW.md` likely still pending sign-off; audio dataset review pending.
- `validate_data.py` warns "no protocol documents marked approved"; `PROTOCOL_INCLUDE_DRAFTS=true` is needed locally.

Steps:
1. Team/supervisor review each protocol Markdown document; either approve synthetic educational text or replace with approved public educational source with verified license/URL.
2. Update `data/protocols/provenance.json` approval statuses/sources; recompute `sha256` checksums after edits (validator checks checksums).
3. Review/freeze scenario labels and retrieval/experiment labels; update `REVIEW.md`/review status fields and split hashes in `data/scenarios/splits.json`.
4. Set `PROTOCOL_INCLUDE_DRAFTS=false` for approved-only mode; verify `validate_data.py` has zero warnings; rebuild/index protocol chunks via default runtime or `scripts/build_index.py`.
5. Add test that approved-only index works once at least one approved doc exists; keep draft fixtures only as labelled dev fixtures if needed.

Acceptance criteria:
- Protocol provenance/checksums pass; approved-only index loads; labels reviewed and frozen before final held-out evaluation.

### P0-4 - Complete and Formalize All Evaluation Experiments

Current gap:
- `scripts/run_evaluation.py --system` measures dev extraction (symptom-level/exact/fabricated/missing), retrieval (doc-level P@1/P@3/R@1/R@3/MRR), routing (66 pairs on first 12 nodes), latency/safety (5 sample default). Local `experiments/dev-system/metrics.json` exists but is gitignored.
- ASR WER, LLM/hybrid extraction, clean-vs-noisy audio, real RAG-vs-LLM with human rubric are not measured.
- System runner does not yet report per-field P/R/F1 breakdown, tool-call accuracy/invalid rate, audit completeness, or hardware/commit/split-hash config.
- WER and tool-call groups show "Not yet measured" on dashboard.

Steps:
1. Freeze dev/validation/test splits and protocol decisions (P0-3) before final held-out runs.
2. Extend `src/triage/evaluation/system_runner.py`:
   - add commit hash, Python/platform/hardware, split checksum, model/embedder name, run date;
   - include per-field extraction metrics and tool-call/agent/audit metrics from existing `agent_metrics.py`;
   - support options for routing pair size / full node pairs and latency sample size;
   - add audio WER integration once P0-1 is done.
3. Run five planned experiments with reproducible configs:
   - Exp1 RAG vs LLM-only (requires P0-2 + human rubric/second reviewer);
   - Exp2 A* vs Dijkstra (already measured synthetically; formalize report with cost equality, explored nodes, runtime p50/p95);
   - Exp3 regex vs LLM vs hybrid extraction;
   - Exp4 clean vs noisy audio WER (requires intelligible audio + real ASR);
   - Exp5 complete vs incomplete descriptions (missing-field/detection/escalation/routing behavior).
4. Write measured artifacts under `experiments/<run_id>/` (`config.json`, `predictions.jsonl` if appropriate, `metrics.json`, `report.md`) following `docs/17_TESTING_AND_EVALUATION.md`; never commit large raw data or secrets.
5. Update `docs/17_TESTING_AND_EVALUATION.md` and final report tables with measured values, n, config, hardware, artifact references; mark any unrun cells "not yet measured".

Acceptance criteria:
- Every reported number traces to a reproducible artifact; no fabricated results; dashboard shows measured groups where artifacts exist and "Not yet measured" elsewhere.

### P1-1 - Database Atomicity, Case List and Real Route Coordinates

Current gap:
- Audit/recommendation/case writes commit in separate repository transactions; audit-before-persist ordering reduces risk but is not single-transaction atomicity.
- No `GET /api/emergency` list endpoint; Control Center uses session-only history.
- No road-node coordinate endpoint; routing map is labelled schematic using node IDs.

Steps:
1. Add a transactional finalization helper in `src/triage/storage/` for recommendation + sources + hospital entries + routes + audit + status transition (single `BEGIN IMMEDIATE` transaction), and cover with failure-injection tests.
2. Add `GET /api/emergency?limit=...` (bounded/validated) returning safe case summaries/statuses; add API tests; update frontend Control Center to fetch it (fallback/clear session semantics) and document contract in `docs/15`/`docs/16`.
3. Add road-node read endpoint, e.g. `GET /api/graph/nodes` (node_id, name, area, optional synthetic lat/lon), validate/filter; update frontend `map_view.py` to draw schematic or coordinate-based map only when coordinates exist; label synthetic map clearly.
4. Update repository/API tests and docs.

Acceptance criteria:
- Transaction failure tests show no partial recommendation/audit/pending state; case list/coordinates endpoints tested; frontend consumes them without hardcoded data.

### P1-2 - Security, Auth and Deployment Hardening

Current gap:
- `API_KEY` exists but request authentication is not enforced.
- Frontend backend URL is local; no TLS/reverse-proxy/auth/CORS/rate-limit design.
- `scripts/check_sensitive_files.py` should run in CI/pre-commit; secrets only local `.env`.

Steps:
1. Decide academic local-only use vs hosted deployment. For local use, document that API must bind to loopback and not be exposed; for any hosted demo implement authentication/authorization, CORS allowlist, HTTPS, upload limits, secret management, and audit of access.
2. If auth is added, implement backend dependency (constant-time comparison/`SecretStr`), tests for 401/403, and frontend config (no secrets in session state/localStorage; avoid putting key in URL).
3. Run dependency/security checks (`pip-audit` if available, `scripts/check_sensitive_files.py`), ensure `.env`/model weights/DB/audio temp are ignored.
4. Update `docs/19_DEPLOYMENT_GUIDE.md` with actual local commands and security preconditions.

Acceptance criteria:
- Local-only scope documented and enforced; any public deployment has auth/TLS/CORS tests; no secrets committed.

### P1-3 - Frontend Final QA and Integration Polish

Current gap:
- Frontend is implemented and AppTest/real-client tested; final manual browser QA walkthrough with real backend and measured artifact still needs human sign-off.
- Control Center session-history limitation and schematic map remain until P1-1 endpoints exist.
- Evaluation dashboard only displays known metric groups; needs check after full artifact schema.

Steps:
1. Start backend/frontend per `app/README.md`; run manual QA checklist on all six pages: text intake, age/fields correction (age blank vs entered), transcript edit, routing tables/schematic, hospital review approve/reject/duplicate conflict, evaluation not-measured/measured, 503/error handling, terminal read-only.
2. Verify frontend after real artifact (`experiments/.../metrics.json`) renders measured groups and metadata; verify no demo/visual-mvp numbers leak.
3. Implement P1-1 frontend follow-ups if added.
4. Record QA sign-off (date, backend commit, artifact run id) in docs/README.

Acceptance criteria:
- Checklist completed without errors; screenshots/notes attached if required by course; no mock data paths.

### P2-1 - Documentation Reconciliation and Repository Cleanup

Current gap:
- `docs/project-status.md` refreshed; some companions still stale (`docs/12_ALGORITHM_DESIGN.md` says planned; `docs/17` has 178-test counts; `docs/08` says scenarios not generated; `docs/19` says fixtures missing; `docs/README.md` reality section may lag; historical audit docs are date-specific).
- Root `README.md` first heading historically malformed (`# ...## Member 3`); team names/license placeholders.
- Full-repo `ruff format --check .` has pre-existing baseline failure in `docs/member_2_task_left.md`.
- Empty placeholder scaffold files in `app/utils/` (`http_session.py`, `net.py`, `transport.py`) remain unused.

Steps:
1. Update stale status/counts/status sections after implementation/evaluation completion; keep historical audit reports clearly labelled historical.
2. Fix root README heading/status table/commands and links; fill team names/supervisor/license only with approval.
3. Fix or exclude markdown baseline formatting (`docs/member_2_task_left.md`) without altering member ownership content; ensure `ruff format --check .` passes.
4. Remove or document unused scaffold files, stale credentials placeholders, and obsolete TODOs.
5. Ensure `.env.example` matches settings (currently includes new runtime settings).

Acceptance criteria:
- Docs say only verified things; all checks clean; links resolve.

### P2-2 - Final Verification, Demo and Viva Readiness

Steps:
1. Freeze final dataset/protocol/labels; run full test/quality suite:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe -m pytest -q
   .venv\Scripts\python.exe -m ruff check .
   .venv\Scripts\python.exe -m ruff format --check .
   .venv\Scripts\python.exe -m mypy
   .venv\Scripts\python.exe scripts\validate_data.py --data-dir data
   .venv\Scripts\python.exe scripts\check_sensitive_files.py
   ```
2. Run final system evaluation and preserve allowed artifacts/summary; update report tables with run ids/config/n.
3. Demo dry-run: backend + frontend + seeded data + measured artifact; viva walkthrough of architecture, A*/Dijkstra, RAG, safety rules, human review, audit, evaluation.
4. Confirm no secrets, no real patient data, no fake claims; tag/release only after supervisor approval.

Acceptance criteria:
- All verification commands pass (or documented baseline exception is fixed); demo works from a clean import/checkout; viva questions in `docs/20_VIVA_PREPARATION.md` answered.

## 3. Recommended Execution Order and Estimated Effort

| Order | Task | Depends on | Est. effort |
|---:|---|---|---:|
| 1 | P0-3 Protocol/label human review + freeze | Team/supervisor | 4-8 h (review dependent) |
| 2 | P0-1 Real intelligible audio + ASR wiring + WER | P0-3 | 10-18 h |
| 3 | P0-2 Real LLM provider + extraction/hybrid eval | Credentials/model choice | 6-12 h |
| 4 | P0-4 Complete experiments + artifact metadata/report | 1-3 | 10-16 h |
| 5 | P1-1 Atomicity + case list/coords endpoints + UI map | P0-4 can run parallel | 8-14 h |
| 6 | P1-2 Security/auth/deployment decision | P1-1 | 4-10 h (hosted adds more) |
| 7 | P1-3 Frontend final QA sign-off | P0/P1 | 3-5 h |
| 8 | P2-1/P2-2 Docs cleanup + final verification/demo | all | 4-8 h |

## 4. Standard Workflow for Each Remaining Task

Use this checklist for every change so the repository stays releasable:

1. Start from latest `main`; update `salman` (or a feature branch) without discarding work:
   ```powershell
   git checkout salman
   git pull --ff-only origin salman
   git fetch origin
   git merge --ff-only origin/main
   ```
2. Implement and test locally. Add/update tests for every behavior change; never bypass validation or fabricate results.
3. Run targeted tests first, then full checks:
   ```powershell
   $env:PYTHONPATH = "src"
   .venv\Scripts\python.exe -m pytest -q
   .venv\Scripts\python.exe -m ruff check .
   .venv\Scripts\python.exe -m ruff format --check src/triage tests scripts
   .venv\Scripts\python.exe -m mypy
   ```
4. Commit with a conventional, scoped message, e.g.:
   ```powershell
   git add <changed-files>
   git commit -m "feat(asr): wire faster-whisper adapter into default runtime"
   ```
   One coherent milestone per commit; do not amend or rewrite unrelated history.
5. Push the working branch:
   ```powershell
   git push -u origin salman
   ```
6. Merge to `main` with normal merge (no force-push):
   ```powershell
   git checkout main
   git pull --ff-only origin main
   git merge --no-ff salman -m "merge: <milestone summary>"
   ```
   Resolve conflicts by preserving both sides' intended functionality; rerun tests after resolution.
7. Push `main` and verify:
   ```powershell
   git push origin main
   git status
   git log --oneline -10
   git branch -vv
   ```

Guardrails:
- Never commit `.env`, API keys, model weights, SQLite files, audio binaries beyond policy, or generated raw predictions unless explicitly allowed.
- Never report an unmeasured metric as a result; use "Not yet measured".
- Never allow the LLM to select resources/routes/eligibility or bypass human review.
- Keep `PROTOCOL_INCLUDE_DRAFTS=false` for approved-only production simulation once docs are approved.
- Preserve existing tests and backend contracts; update interface docs when signatures change.

## 5. Definition of Full-Project Complete

- [ ] Audio/ASR wired to real/fake adapter with end-to-end tests and safe fallback; intelligible audio dataset approved; real WER measured and reported.
- [ ] Real LLM provider configured locally; extraction/hybrid evaluation run; fallback and redaction verified; provider documented.
- [ ] Protocol docs and all labels reviewed/approved/frozen; checksums/splits validated; approved-only index works.
- [ ] All five evaluation experiments run reproducibly with artifacts, n/config/hardware/commit metadata, and no fabricated numbers; dashboard shows measured groups.
- [ ] Transactional persistence, optional case-list/coordinate APIs, and frontend integration completed (or explicitly documented as out of scope).
- [ ] Security/auth/deployment scope decided and documented; no secrets; local/remote boundary safe.
- [ ] Full tests/quality/validation/security scripts pass; manual QA/demo/viva dry-run signed off.
- [ ] Docs/README/status/viva/license/team metadata reconciled and accurate.
