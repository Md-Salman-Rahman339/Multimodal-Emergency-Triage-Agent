# Verified Project Status

Status is based on repository contents inspected for this documentation pass. A dependency declaration, package directory, or plan is not evidence that a feature works. “Implemented” is reserved for behavior present in code and verified by a test or execution; otherwise use “Scaffolded” or “Planned.”

| Area | Status | Repository evidence | Next action |
|---|---|---|---|
| Project metadata and package layout | Scaffolded | `pyproject.toml`; `src/triage/` package directories | Agree on contract boundaries and package conventions |
| Architecture documentation | Documented design | Existing `docs/architecture/` notes and new diagrams | Review contracts with all module owners |
| Synthetic text dataset | Planned | `data/scenarios/` directory, no scenario files found | Build deterministic generator and held-out split |
| Synthetic audio | Planned | `data/audio/` contains only `.gitkeep`; audio is ignored | Decide synthetic audio provenance and manifest before samples |
| Road graph/resources/protocol corpus | Planned | `data/graph/README.md`, `data/protocols/README.md` only | Define synthetic fixtures and source metadata |
| Speech recognition | Planned | `src/triage/speech/__init__.py`; faster-whisper declared | Implement injected adapter and offline tests |
| Information extraction | Planned | `src/triage/nlp/__init__.py`; no extractor/tests | Define Pydantic fields, regex baseline, and null behavior |
| Core data contracts | Planned | `src/triage/core/__init__.py` only | Implement shared contracts with two reviews per repo guidance |
| RAG / embeddings / FAISS | Planned | `src/triage/rag/__init__.py`; libraries declared; `build_index.py` is TODO | Build corpus/chunk metadata and retrieval tests |
| A* | Planned | `src/triage/routing/__init__.py` only | Implement heap-based A* and admissibility tests |
| Dijkstra | Planned | `src/triage/routing/__init__.py` only | Implement baseline and compare with NetworkX |
| Ambulance/hospital selection | Planned | `src/triage/resources/__init__.py` only | Implement filter-first deterministic selection |
| Agent/tool orchestration | Planned | `src/triage/agent/__init__.py` only | Implement allowlisted injected tools and bounded orchestration |
| Safety rules | Documented design; code planned | `src/triage/safety/__init__.py`; policies exist in docs/instructions | Implement fail-closed validation and tests |
| FastAPI backend | Planned | `src/triage/api/__init__.py` only | Build app factory/routes against proposed contract |
| SQLite persistence/audit | Planned | `src/triage/storage/__init__.py`; seed script is TODO | Implement schema/repository and audit state transitions |
| Streamlit frontend | Planned | `app/app.py` contains a TODO only; UI dependencies optional | Implement six pages with empty/error states |
| Evaluation harness | Planned | `src/triage/evaluation/__init__.py`; runner is TODO | Implement metrics on held-out synthetic data |
| Tests | Minimal smoke test | `tests/unit/test_import.py` checks only `import triage` | Add unit and API tests as modules are implemented |
| Deployment | Planned local workflow | Deployment note explicitly says not production approved | Document runnable local commands after entry points exist |
| License | Not selected | No `LICENSE` file present in inventory | Select a license with project/University approval before distribution |

## Current Verification Boundary

`pyproject.toml` declares Python `>=3.10,<3.13`, application dependencies, optional UI/evaluation groups, and Ruff/MyPy/pytest configuration. These declarations do not confirm successful installation, model availability, external provider selection, API behavior, dataset presence, or benchmark results. No test result or metric is claimed by this document.

## Recommended First Implementation Task

Agree and implement the shared Pydantic contracts in `src/triage/core/`, beginning with case/input, `PatientFields`, urgency/review state, resource, route, recommendation, and audit-event models. Add tests for null preservation, invalid age/state, serialization, and synthetic-only scope. This gives parallel teams stable contracts without prematurely coupling frameworks or external services.