# Multimodal Emergency Triage Agent

An academic project blueprint and early Python scaffold for exploring Bangla text/audio intake, structured information extraction, protocol retrieval, simulated routing, and human-supervised recommendations.

> **Academic simulation only.** This project is not a medical device or clinical decision system. It must not be used for real emergencies, diagnosis, dispatch, or real patient data. Resources, road networks, scenarios, and outputs are synthetic. Human review is required for important recommendations.

## Visual MVP (Stage 1 — Streamlit)

**Live app:** <https://md-salman-rahman339-multimodal-emergency--visual-mvpapp-457ttz.streamlit.app/>

A working, self-contained Streamlit visual prototype lives in [`visual-mvp/`](visual-mvp/README.md).
It demonstrates the simulated six-page workflow: Emergency Control Center, Emergency Input & Audio Processing, Patient Information Extraction, Ambulance Routing & Optimization, Hospital Recommendation, and AI Evaluation Dashboard.

```powershell
cd visual-mvp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

See [`visual-mvp/README.md`](visual-mvp/README.md) for full setup, page descriptions, simulation limitations, and Streamlit Community Cloud deployment steps.

## Current Status

The repository is at scaffold stage. Package directories and dependency metadata exist, but the application modules, API routes, database, dashboard, algorithms, RAG pipeline, ASR integration, and evaluation harness are not implemented. The Streamlit entry point and utility scripts contain TODO placeholders. The only current unit test checks that `triage` imports. See [verified project status](docs/project-status.md).

## Problem and Objectives

Emergency descriptions can be incomplete, noisy, multilingual, and time-sensitive. This project will study how speech recognition, structured extraction, retrieval, graph search, and deterministic constraints can be combined into an explainable workflow for an operator. The objective is an academic simulation, not automated clinical triage or dispatch.

Planned objectives:

- Accept Bangla text and audio and preserve unknown information as unknown.
- Retrieve approved synthetic/educational reference material with source attribution.
- Compare custom A* routing with Dijkstra on a synthetic weighted graph.
- Filter simulated ambulances and hospitals using explicit deterministic constraints.
- Require human review and retain an auditable record of simulated decisions.
- Evaluate the system on separated synthetic development and test data without inventing results.

## Architecture and Workflow

The design uses a Streamlit presentation layer, FastAPI transport, injected AI adapters, deterministic routing/resource algorithms, constrained orchestration and safety checks, and SQLite plus FAISS-backed retrieval. These are design targets, not claims that the workflow currently runs.

```mermaid
flowchart LR
	U[Operator] --> UI[Planned Streamlit UI]
	UI --> API[Planned FastAPI API]
	API --> ORCH[Constrained orchestration]
	ORCH --> ASR[ASR and extraction]
	ORCH --> RAG[Protocol retrieval]
	ORCH --> ROUTE[Deterministic routing and filters]
	ASR --> SAFE[Safety checks and human review]
	RAG --> SAFE
	ROUTE --> SAFE
	SAFE --> STORE[Planned SQLite audit storage]
	SAFE --> OUT[Operator-reviewed simulation output]
```

Detailed flows and diagrams are in [architecture diagrams](docs/architecture/diagrams.md).

## Planned Features

All user-facing features below are **Planned** unless marked otherwise in the [status register](docs/project-status.md): Bangla text/audio intake; ASR and editable transcripts; structured patient-related fields; missing-field display; protocol retrieval; A*/Dijkstra comparison; simulated ambulance and hospital filtering; human approval/rejection; audit history; and an evaluation dashboard.

The proposed dashboard has six views: Emergency Control Center, Input and Audio Processing, Information Extraction, Routing, Hospital Recommendation, and Evaluation. The proposed API contract is documented separately and is not yet exposed by this repository.

## Technology

Declared project dependencies include Python, Pydantic, FastAPI, NetworkX, NumPy, Pandas, FAISS CPU, Sentence Transformers, faster-whisper, and HTTPX. Optional dependency groups include Streamlit/Plotly, JiWER/scikit-learn, and development tools. SQLite is planned and available in Python's standard library. See [technology choices and learning resources](docs/project-blueprint.md#technology-stack).

## Repository Layout

```text
src/triage/       Python package boundaries (currently initializer-only)
app/              Planned Streamlit presentation entry point
data/             Synthetic data locations and READMEs; no scenario corpus yet
scripts/           Dataset/index/database/evaluation TODO entry points
tests/             Offline tests; currently one package-import test
docs/              Setup, architecture, safety, roadmap, and project blueprint
experiments/       Measured evaluation outputs only; currently empty
```

## Setup and Checks

Use Python 3.11 as recommended by the project workflow; `pyproject.toml` currently permits Python `>=3.10,<3.13`.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,ui,eval]"
Copy-Item .env.example .env
ruff check .
ruff format --check .
mypy
pytest
```

The backend and dashboard do not yet have runnable entry points, so there is no application start command at this stage. Setup details: [environment setup](docs/getting-started/environment-setup.md), [installation](docs/getting-started/installation.md), [first run status](docs/getting-started/first-run.md).

## Documentation

- [Project overview, requirements, stack, and learning resources](docs/project-blueprint.md)
- [System architecture and data flow](docs/architecture/system-architecture.md)
- [Architecture diagrams](docs/architecture/diagrams.md)
- [Algorithms and AI concepts](docs/algorithms-and-ai.md)
- [Database and synthetic dataset plan](docs/data-and-database.md)
- [Proposed API and six-page UI](docs/api-and-ui.md)
- [Agent tools, safety, and failure handling](docs/agent-and-safety.md)
- [Testing and evaluation plan](docs/evaluation/evaluation-plan.md)
- [Ten-phase development roadmap](docs/roadmap/development-roadmap.md)
- [Deployment constraints](docs/deployment/production-checklist.md)
- [Viva and presentation preparation](docs/viva-preparation.md)
- [Verified project status](docs/project-status.md)
- [Team guide and contribution workflow](docs/TEAM_GUIDE.md), [CONTRIBUTING.md](CONTRIBUTING.md)

No license has been selected; no license grant is implied.

## Team

Team member names, GitHub handles, and role assignments are TBD. Current role placeholders A–D are in the [team guide](docs/TEAM_GUIDE.md).
