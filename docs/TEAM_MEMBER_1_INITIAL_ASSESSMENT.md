# Team Member 1 - Initial Repository Assessment

**Project:** Multimodal Emergency Triage Agent (academic simulation)
**Member:** 1 - System Architecture, Backend, Database and Data Engineering
**Developer:** Md. Salman Rohoman Nayeem
**Assessment date:** 2026-12-24
**Inspected commit:** `4924472` (`Update team member name in guide`)
**Working branch after inspection:** `salman` (fast-forwarded to `4924472`)

> This assessment is based only on files and commands executed in the repository. A
> declared dependency, placeholder package, or design document is not treated as an
> implemented feature. No behavior is claimed unless it was verified.

## 1. Current Project Architecture

The repository contains two clearly separated parts:

1. **Stage 1 visual prototype (`visual-mvp/`)** - a self-contained Streamlit
   application that reads CSV fixtures from `visual-mvp/data/` and keeps state in
   session state. It has no backend, database, or AI modules. Its evaluation page
   contains illustrative demo values and is not a measured evaluation result.
2. **Full-system scaffold (`src/triage/`, `app/`, `scripts/`, `tests/`)** - an
   installable package with planned module boundaries, dependency metadata, CI
   configuration, and placeholder files. No full-system implementation exists yet.

The target full-system architecture is documented in
[`03_SYSTEM_ARCHITECTURE.md`](03_SYSTEM_ARCHITECTURE.md):

| Layer | Target location | Status |
|---|---|---|
| Presentation | `app/` (Streamlit) | Placeholder only |
| API | `src/triage/api/` (FastAPI) | Placeholder package only |
| AI processing | `src/triage/speech/`, `nlp/`, `llm/` | Placeholder packages only |
| RAG and knowledge | `src/triage/rag/`, `data/protocols/` | Placeholder package / README only |
| Routing and resources | `src/triage/routing/`, `resources/`, `data/graph/` | Placeholder packages / README only |
| Agent orchestration | `src/triage/agent/` | Placeholder package only |
| Safety and review | `src/triage/safety/` | Placeholder package only |
| Storage and audit | `src/triage/storage/` | Placeholder package only |
| Contracts and configuration | `src/triage/core/`, `config/` | Placeholder packages only |
| Evaluation | `src/triage/evaluation/`, `scripts/run_evaluation.py` | Placeholder package / TODO script |

The end-to-end target workflow is: text/audio input -> ASR for audio -> Bangla/Banglish
normalization and structured extraction -> missing-field detection -> protocol
retrieval (RAG) -> deterministic ambulance filtering and A*/Dijkstra routing ->
hospital eligibility filtering and ranking -> agent draft composition -> safety
validation -> human review (`pending_review` -> `approved` or `rejected`) -> SQLite
persistence and ordered audit events -> dashboard and evaluation.

## 2. Existing Implementation Status

### 2.1 Implemented and verified

| Item | Evidence | Verification |
|---|---|---|
| Documentation set (docs 01-24 plus companion docs) | Files exist in `docs/` | Inspected |
| Stage 1 `visual-mvp/` Streamlit prototype | `visual-mvp/app.py`, `pages/`, `utils/`, CSV data | Present; not re-run during this inspection |
| Safe placeholder boundary in `app/` | `app/app.py` and `app/utils/*.py` contain placeholders; historical unsafe code removed | Inspected |
| Sensitive-file pre-commit guard | `scripts/check_sensitive_files.py` | Inspected; not executed |
| Python package scaffold | `pyproject.toml`, `src/triage/*/__init__.py` | Import smoke test passes |
| Baseline checks on placeholders | `tests/unit/test_import.py` | See section 8 |

### 2.2 Partially implemented or scaffolded

| Item | Current state | Gap |
|---|---|---|
| Package metadata | `pyproject.toml` declares dependencies, Ruff, MyPy strict for `src/triage`, pytest | No project dependencies installed in a supported local environment (see section 8) |
| CI workflow | `.github/workflows/ci.yml` runs Ruff, format, MyPy, pytest on PRs and pushes to `develop`/`main` | Does not trigger on push to `salman`; CI has not been observed running |
| `scripts/seed_db.py` | Docstring plus `# TODO(owner)` | No implementation |
| `scripts/generate_scenarios.py` | Docstring plus `# TODO(owner)` | No implementation |
| `scripts/build_index.py` | Docstring plus `# TODO(owner)` | No implementation |
| `scripts/run_evaluation.py` | Docstring plus `# TODO(owner)` | No implementation |
| `tests/conftest.py` | Docstring plus `# TODO(owner)` | No fixtures |
| `app/app.py`, `app/utils/clients.py` | Docstrings / empty files | No dashboard or API client |
| Shared interface agreement | `docs/INTERFACE_AGREEMENT.md` exists | Status is "Proposed, to be ratified"; not approved in the repository |

### 2.3 Not implemented

| Area | Missing files / behavior |
|---|---|
| Core contracts | `src/triage/core/enums.py`, `models.py`, `exceptions.py` do not exist |
| Configuration | `src/triage/config/settings.py` does not exist |
| Storage | `src/triage/storage/schema.sql`, `db.py`, `repository.py`, `audit.py` do not exist |
| API | `src/triage/api/main.py`, `deps.py`, `errors.py`, `schemas.py`, `routes/*` do not exist |
| Data validation | `scripts/validate_data.py` does not exist |
| Seeds | `scripts/seed_db.py` has no implementation |
| Tests | Only `tests/unit/test_import.py` exists; `tests/api/`, `tests/integration/`, `tests/e2e/`, `tests/evaluation/` contain only `.gitkeep` |
| Synthetic full-system datasets | `data/scenarios/`, `data/graph/`, `data/protocols/` contain README only; `data/audio/` contains only `.gitkeep`; no `data/scenarios/text/*.jsonl`, `data/scenarios/splits.json`, `data/audio/manifest.jsonl`, or protocol corpus exists |
| Other members' modules | `speech/`, `nlp/`, `llm/`, `rag/`, `agent/`, `safety/`, `routing/`, `resources/`, `evaluation/` contain only package placeholders |

## 3. Existing Technologies and Dependencies

Declared in `pyproject.toml`:

- Python `>=3.10,<3.13` (CI uses 3.11; README recommends 3.11).
- Runtime: Pydantic v2, pydantic-settings, FastAPI, Uvicorn, NetworkX, NumPy,
  Pandas, FAISS CPU, Sentence Transformers, faster-whisper, python-multipart, HTTPX.
- Optional UI: Streamlit, Plotly.
- Optional evaluation: JiWER, scikit-learn.
- Development: pytest, pytest-cov, Ruff, MyPy, pre-commit, pip-audit.

Environment findings from actual inspection:

- There is no tracked `.env`; `.env.example` exists.
- The workspace `.venv/` is a Python **3.14.5** environment created from
  `C:\msys64\mingw64\bin\python.exe`. Python 3.14 is outside the project's
  `requires-python` range and the environment has no installed project packages.
- `visual-mvp/.venv/` uses Python **3.12.7** and contains Stage 1 UI and tooling
  packages (including Ruff, MyPy, pytest, Streamlit, Pandas, Plotly). It does not
  contain Pydantic, FastAPI, pydantic-settings, or HTTPX.
- The default `python` on PATH is 3.14.5 (MSYS2/MinGW), which the project docs warn
  against for wheel compatibility and which violates `requires-python`.

This is an environment blocker for running contract/storage/API tests. A supported
Python 3.11 or 3.12 environment with `pip install -e ".[dev,ui,eval]"` is required
before M1-02 implementation tests can be claimed.

## 4. Existing Git Status, Branches and Commit History

Remote: `origin` = `https://github.com/Md-Salman-Rahman339/Multimodal-Emergency-Triage-Agent.git`

State found at inspection time:

- Current branch: `main`.
- `main` was at `a0d9ee9`, one commit **behind** `origin/main` (`4924472`).
- Uncommitted modification existed in `docs/21_TEAM_MEMBER_1_GUIDE.md` setting the
  member name to `Md.Salman Rohoman Nayeem`. This duplicated the change already
  present in `origin/main` commit `4924472`, differing only by trailing whitespace.
- `salman` was at `813b114` (equal to `origin/salman`), behind `main` by one merge
  commit and behind `origin/main` by two commits.
- `git stash list` was empty; no other branches existed locally or remotely.
- `salman` already contains 59 pre-existing commits from earlier project
  documentation work. These are the baseline; the 30-commit requirement for this
  work applies to new, meaningful Team Member 1 commits.

Safe resolution applied during inspection (no history rewrite, no force-push):

1. `git stash push -- docs/21_TEAM_MEMBER_1_GUIDE.md` preserved the uncommitted edit
   (`stash@{0}` remains available and was intentionally not dropped).
2. `git merge --ff-only origin/main` fast-forwarded local `main` to `4924472`.
3. `git switch salman`.
4. `git merge --ff-only main` fast-forwarded `salman` to `4924472`.

Result: `main` = `origin/main` = `4924472`; `salman` = `4924472` and is ahead of
`origin/salman` by two fast-forwardable commits (not yet pushed).

## 5. Architectural Problems and Inconsistencies Found

These require resolution before or during the relevant subtask; none have been
silently changed.

1. **Interface Agreement is still Proposed.** The README and integration guide say
   contracts must be ratified before parallel implementation, but
   `INTERFACE_AGREEMENT.md` has status "Proposed" and a pending change log. Member 1
   must obtain team confirmation before freezing contracts.
2. **Audio upload ownership is contradictory.** `09_ASR_IMPLEMENTATION.md` section 6
   says the upload endpoint calls the injected `ASRService`; the
   `INTERFACE_AGREEMENT.md` orchestration order, `13_AI_AGENT_DESIGN.md`
   (`transcribe_audio` tool) and `18_INTEGRATION_GUIDE.md` place transcription inside
   `Orchestrator.process`. The canonical boundary and ASR failure response must be
   agreed with Members 2 and 3 before M1-08.
3. **Repository protocol signature drift.**
   - `INTERFACE_AGREEMENT.md` defines `CaseRepository.save_fields(case_id, fields,
     method)`; `18_INTEGRATION_GUIDE.md` defines `save_fields(case_id, fields)`.
   - `INTERFACE_AGREEMENT.md` uses `AmbulanceRecommendation` with
     `selected_ambulance_id` / `selected_route`; `18_INTEGRATION_GUIDE.md` describes
     `selected: SelectedAmbulance | None` and `astar_route` / `dijkstra_route`.
   - `INTERFACE_AGREEMENT.md` defines `AmbulanceService.recommend(origin_node_id)`;
     `18_INTEGRATION_GUIDE.md` adds an optional `ambulance_node_ids` parameter.
   - `INTERFACE_AGREEMENT.md` names `ReviewDecisionModel`; `18_INTEGRATION_GUIDE.md`
     names `ReviewDecision`.
   One canonical definition must be agreed and documented in `INTERFACE_AGREEMENT.md`
   and tests before implementation.
4. **Age constraint mismatch.** `PatientFields` in `INTERFACE_AGREEMENT.md` allows
   `age_years` `ge=0, le=120`, while `07_DATABASE_DESIGN.md` has SQL
   `CHECK (age_years IS NULL OR 0 < age_years <= 120)`. Age `0` would pass Pydantic
   and fail SQLite. Confirm whether newborn age `0` is valid and align contract, DDL,
   and tests.
5. **`schema_version` DDL is underspecified.** The sketch declares `version` and
   `applied_at` without a primary key or uniqueness guarantee. A deterministic
   version-recording convention is needed.
6. **`human_reviews` duplicate-decision constraint needs a decision.** The design
   requires duplicate/conflicting decisions on a closed case to be rejected, but the
   table sketch has no uniqueness constraint per case. Decide whether to enforce
   `UNIQUE(case_id)` in SQLite in addition to the transactional state check.
7. **Audio failure semantics are undecided.** `15_BACKEND_API_DESIGN.md` leaves open
   whether an ASR failure returns 503 without a case or creates a `failed` case with
   an audit event and returns 503 plus `case_id`. A single behavior must be chosen
   and documented alongside the audio ownership decision.
8. **API schema file location differs.** `21_TEAM_MEMBER_1_GUIDE.md` expects
   `src/triage/api/schemas.py`; `15_BACKEND_API_DESIGN.md` mentions
   `src/triage/api/schemas/` (directory). The agreed layout should use
   `src/triage/api/schemas.py` as listed in the guide and deliverable manifest unless
   the team decides otherwise.
9. **Config surface is incomplete.** `.env.example` and `docs/19_DEPLOYMENT_GUIDE.md`
   differ from the settings listed in `21_TEAM_MEMBER_1_GUIDE.md` (for example
   `top_k`, `max_upload_mb`, `max_audio_seconds`, `api_base_url`,
   `allow_llm_explanation`). M1-03 must define the full validated settings object;
   whether new variables are added to `.env.example` should be agreed with the team.
10. **Evaluation summary artifact location is unspecified.** `GET /api/evaluation/summary`
    must read a measured `metrics.json` from a known path without exposing raw file
    paths, but no artifact directory convention is fixed beyond
    `experiments/<run_id>/` in `17_TESTING_AND_EVALUATION.md`.
11. **Fixture ownership and format timing.** Full-system data does not exist yet.
    M1-06 validation and M1-04 seeding depend on Members 2, 3 and 4 delivering
    fixtures in the agreed schemas; `visual-mvp/data/*.csv` has a different schema and
    must not be treated as full-system fixtures.
12. **CI triggers only on `develop`/`main`.** Pushes to `salman` do not trigger CI.
    Verification must be run locally, and a PR to `main` is needed for CI coverage.
13. **Stage 1 `visual-mvp/` isolation.** It must remain self-contained and is not
    modified by backend work; its evaluation values are illustrative and must not be
    cited as measured results.
14. **Environment mismatch.** The repository declares Python `<3.13`, but the active
    `.venv` is Python 3.14.5 and unusable; this must be fixed before implementing
    code that requires Pydantic/FastAPI.

## 6. Dependencies Between Member 1 and Other Members

| Dependency | From | Needed for | Confirmation required |
|---|---|---|---|
| `PatientFields` semantics, unknown/null rules, `TranscriptResult`, extraction method rules | Member 2 | `core/models.py`, API schemas, storage of patient info and transcripts | Yes - contract ratification |
| `RecommendationDraft`, `SafetyResult`, `Orchestrator`, tool schemas and audit event emission | Member 3 | Recommendation/review/audit API integration, storage fields | Yes |
| `RouteResult`, `AmbulanceRecommendation`, `HospitalRecommendation`, resource listings, required-facility source | Member 4 | Resource/recommendation API endpoints and storage tables | Yes |
| Synthetic text/audio/protocol/graph/resource fixtures | Members 2, 3, 4 | `validate_data.py`, `seed_db.py`, integration tests | Yes - formats and timing |
| Full dashboard API client expectations | Member 4 | API request/response shapes and error envelope | Yes |
| Evaluation artifacts (`metrics.json`) location/format | Member 4 | `GET /api/evaluation/summary` | Yes |

Member 1's storage and API layers must integrate these through the shared contracts
and protocols, not by importing concrete AI/algorithm implementations into routes.

## 7. Recommended Implementation Sequence

1. **M1-01** - ratify/complete architecture and documentation, record decisions and
   dependency boundaries.
2. **Set up a supported Python environment** (Phase 2 prerequisite) so Ruff, MyPy,
   pytest and project dependencies run before code tests are claimed.
3. **M1-02** - implement shared enums, Pydantic models and domain exceptions with
   contract tests; request team review.
4. **M1-03** - implement validated settings with secret-safe representation.
5. **M1-04** - implement SQLite schema, connection/transaction helpers and status
   versioning; align DDL with contracts.
6. **M1-05** - repositories and ordered append-only audit log, including review
   persistence and state-transition guards.
7. **M1-06** - data validation script once fixture formats are confirmed; can be
   developed against documented schemas and skipped cleanly when fixtures are absent.
8. **M1-07** - FastAPI app factory, dependency injection, correlation IDs, unified
   error envelope.
9. **M1-08** - emergency intake, case retrieval, transcript and field edit endpoints
   using injected service protocols and fakes.
10. **M1-09** - resources and recommendation endpoints using Member 4 interfaces.
11. **M1-10** - approve/reject review endpoints, audit query, evaluation summary.
12. **M1-11** - full offline contract/storage/API/security test suite.
13. **M1-12** - integration with Members 2, 3 and 4 using fakes first, then real
    adapters where available.
14. **M1-13** - documentation, viva preparation, final verification and merge
    preparation.

## 8. Verification Boundary (What Was Actually Run)

During this inspection the following commands were run in the repository:

- `ruff check .` (using the Python 3.12.7 `visual-mvp/.venv` tooling) - passed.
- `ruff format --check .` (same environment) - passed.
- `mypy` (same environment) - passed on the 14 placeholder source files.
- `pytest -q` (same environment) - `tests/unit/test_import.py` passed (1 test).

Limitations of that verification:

- The project's full dependency set (Pydantic, FastAPI, pydantic-settings, HTTPX,
  etc.) is not installed in either available environment, so no contract, storage,
  or API tests could be run or are claimed.
- The `visual-mvp/.venv` tool versions may differ from a freshly installed project
  environment; results must be re-run after environment setup.
- No network calls were made and no remote push was performed.
- No full-system implementation was verified because none exists.

## 9. Items Requiring Confirmation From Other Team Members

1. Ratify or amend `INTERFACE_AGREEMENT.md`, resolving the signature/model naming
   drift in section 5.
2. Confirm the canonical `PatientFields` age range (whether `0` is allowed) and
   unknown/null semantics.
3. Confirm the `CaseRepository` and `AuditRepository` method signatures and the
   `AmbulanceRecommendation`/`RecommendationDraft` field shapes.
4. Confirm the audio failure behavior (create failed case vs reject without case).
5. Confirm fixture delivery formats and dates for full-system data and protocol
   provenance.
6. Confirm the evaluation artifact path and JSON shape consumed by the evaluation
   summary endpoint.
7. Confirm whether `api/schemas.py` is the single transport schema module.
8. Confirm any additional settings names before adding them to `.env.example`.

## 10. Summary

The repository is at a clean documentation-and-scaffold baseline: the target design
is well documented, the Stage 1 prototype exists separately, and the full-system
backend/storage/contracts/API are not implemented. Team Member 1 owns the backend
foundation and must deliver the shared contracts, configuration, SQLite storage and
audit layer, validation/seed scripts, FastAPI application and endpoints, and offline
tests, while coordinating contract ratification and fixture/interface dependencies
with Members 2, 3 and 4.

## 11. M1-01 Architecture Review Update (2026-12-24)

During M1-01 the target architecture in
[`03_SYSTEM_ARCHITECTURE.md`](03_SYSTEM_ARCHITECTURE.md) was reviewed and updated:

- Added an explicit current-implementation baseline and recorded architecture
  decisions in sections 1.1 and 1.2.
- Updated path mapping and layer ownership, high-level and detailed component
  diagrams, DFD, processing sequence, tool integration boundary, ERD and failure
  boundaries.
- Recorded nine open decisions (`OD-01` to `OD-09`) in section 12 of the
  architecture document, including audio upload ownership, contract signature drift,
  age-range mismatch, setting surface, review uniqueness, evaluation artifacts,
  fixture delivery, Python environment and schema versioning.
- No implementation code, interface changes, database DDL, or package installation
  was performed in M1-01. `INTERFACE_AGREEMENT.md` remains Proposed until team
  ratification.

The relevant open decisions are required inputs for M1-02 through M1-10 as indicated
in `03_SYSTEM_ARCHITECTURE.md` section 12.
