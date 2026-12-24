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
| FastAPI backend | Planned | `src/triage/api/__init__.py` only | Build app factory/routes against proposed contract |
| SQLite schema, database helpers and seeding | Implemented and unit-tested | `src/triage/storage/schema.sql`, `db.py`; `scripts/seed_db.py`; `tests/unit/test_storage.py` | Deliver real synthetic fixtures from M2/M3/M4; run seed against them |
| SQLite repositories and audit write layer | Implemented and unit-tested | `src/triage/storage/repository.py`, `audit.py`; `tests/unit/test_repository.py`, `test_audit.py` | Wire repositories into API dependencies/endpoints (M1-07/M1-08/M1-10) |
| Full Streamlit dashboard (`app/`) | Planned | `app/app.py` placeholder; UI dependencies optional | Implement six pages with empty/error states calling API |
| Evaluation harness | Planned | `src/triage/evaluation/__init__.py`; runner TODO | Implement metrics on held-out synthetic data |
| Tests | Initial unit coverage | `tests/unit/test_import.py`, `test_contracts.py`, `test_settings.py`, `test_storage.py`, `test_audit.py`, `test_repository.py`, `test_validate_data.py` (145 tests passing offline) | Add API/integration tests as modules are implemented |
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
repositories/audit and synthetic dataset validation tests pass offline in a Python
3.12.7 environment (`pytest`: 145 passed; `ruff check`, `ruff format --check` and
strict `mypy` pass). Validation was tested with temporary synthetic fixtures; the
real `data/` directories still contain placeholders so validation reports missing
fixtures as expected. No FastAPI route, evaluation metric or other runtime behavior
is claimed until its subtask is implemented and verified.

## Recommended First Implementation Task

1. Team review/ratification of `docs/INTERFACE_AGREEMENT.md`, including the M1-02/03
   alignment additions and open decisions OD-01..OD-09 in
   `docs/03_SYSTEM_ARCHITECTURE.md` (OD-03/05/07/09 now have M1-04 provisional
   resolutions awaiting confirmation).
2. Confirm fixture formats/delivery with M2/M3/M4 (OD-07), run
   `scripts/validate_data.py` and `scripts/seed_db.py` on delivered data, then
   implement the FastAPI factory/endpoints (M1-07/M1-08) against tested repositories.
