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
| Road graph/resources/protocol corpus | Planned | `data/graph/README.md`, `data/protocols/README.md` only | Define synthetic fixtures and source metadata |
| Dataset validation script | Implemented and unit-tested | `scripts/validate_data.py`; `tests/unit/test_validate_data.py` | Run on delivered fixtures; confirm documented formats (OD-07) with M2/M3/M4 |
| Speech recognition (`src/triage/`) | Planned | `src/triage/speech/__init__.py`; faster-whisper declared | Implement injected adapter and offline tests |
| Information extraction | Planned | `src/triage/nlp/__init__.py`; no extractor/tests | Define Pydantic fields, regex baseline, null behavior |
| Core data contracts | Implemented and unit-tested | `src/triage/core/enums.py`, `models.py`, `exceptions.py`, `__init__.py`; `tests/unit/test_contracts.py` | Team review/ratification of contract additions; proceed to storage/API |
| Application settings | Implemented and unit-tested | `src/triage/config/settings.py`; `tests/unit/test_settings.py`; `.env.example` defaults | Confirm setting names/bounds with team (OD-04); keep `.env` untracked |
| RAG / embeddings / FAISS | Planned | `src/triage/rag/__init__.py`; libraries declared; `build_index.py` TODO | Build corpus/chunk metadata and retrieval tests |
| A* | Planned | `src/triage/routing/__init__.py` only | Implement heap-based A* and admissibility tests |
| Dijkstra | Planned | `src/triage/routing/__init__.py` only | Implement baseline and compare with NetworkX |
| Ambulance/hospital selection | Planned | `src/triage/resources/__init__.py` only | Implement filter-first deterministic selection |
| Agent/tool orchestration | Planned | `src/triage/agent/__init__.py` only | Implement allowlisted injected tools and bounded orchestration |
| Safety rules | Documented design; code planned | `src/triage/safety/__init__.py`; policies in docs | Implement fail-closed validation and tests |
| FastAPI backend | Implemented and tested with fakes | `src/triage/api/main.py`, `deps.py`, `errors.py`, `schemas.py`, `services.py`, `routes/*`; `tests/api/`; `tests/integration/test_workflow.py` | Integrate real M2/M3/M4 adapters via `create_app`; enforce auth before any non-local exposure |
| SQLite schema, database helpers and seeding | Implemented and unit-tested | `src/triage/storage/schema.sql`, `db.py`; `scripts/seed_db.py`; `tests/unit/test_storage.py` | Deliver real synthetic fixtures from M2/M3/M4; run seed against them |
| SQLite repositories and audit write layer | Implemented and unit-tested | `src/triage/storage/repository.py`, `audit.py`; `tests/unit/test_repository.py`, `test_audit.py` | Exposed through API routes; integrate real orchestrator/resources and fixtures |
| Full Streamlit dashboard (`app/`) | Planned | `app/app.py` placeholder; UI dependencies optional | Implement six pages with empty/error states calling API |
| Evaluation harness | Planned | `src/triage/evaluation/__init__.py`; runner TODO | Implement metrics on held-out synthetic data |
| Tests | Unit, API and integration coverage (fakes/temp DB) | `tests/unit/` (7 files, 149 tests including import smoke), `tests/api/` (6 files, 29 tests), `tests/integration/test_workflow.py` (4 tests): 178 tests passing offline | Add real-adapter integration, Streamlit/E2E and measured evaluation tests when those components exist |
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

## Recommended First Implementation Task

1. Team review/ratification of `docs/INTERFACE_AGREEMENT.md` and final confirmation
   of open decisions OD-01..OD-09 (OD-01 audio ownership and OD-02 naming/signature
   drift remain critical; OD-03/05/07/09 have provisional M1-04 resolutions).
2. M2/M3/M4 deliver real adapters, fixtures and dashboard; inject the real
   orchestrator/resources into `create_app`, run `validate_data.py`/`seed_db.py`
   and verified end-to-end tests, then measure evaluation experiments.
3. Review merge of `salman` into `main` (pending explicit maintainer confirmation).
