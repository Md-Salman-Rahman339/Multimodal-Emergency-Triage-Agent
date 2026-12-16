# TASK: SCAFFOLD THE PROJECT, SET UP VENV, AND ORGANIZE TEAM GIT WORKFLOW

You are GitHub Copilot (agent mode) acting as a Senior AI Engineer and Tech Lead for a **4-member university team**. Project: **Multimodal Emergency Triage Agent**, an academic simulation (no real dispatch, no real patient data) that takes Bangla voice/text emergency input and produces structured patient fields, urgency, a simulated ambulance route and hospital, with human review for critical or uncertain cases.

**Pipeline:** Input (Bangla voice/text) → ASR + NLP (faster-whisper → text → fields) → RAG (protocols) → AI Agent (tool calling + A*/Dijkstra) → Safety (human review) → Output (dashboard + audit log).

**Stack (fixed):** Python 3.11 · faster-whisper · LLM API (behind an interface) · Pydantic · multilingual-e5 + FAISS · NetworkX (A*, Dijkstra) · FastAPI · Streamlit · SQLite · Plotly · pytest · JiWER · scikit-learn · Pandas · Ruff · MyPy.

Your job in this session is ONLY:
1. Create the folder structure (with placeholder files).
2. Create the virtual environment and dependency files.
3. Create the team guideline documents (below) that all 4 members and future Copilot sessions will follow.
4. Initialize Git properly and push everything to GitHub in an organized way, with issues for each member.

**Do NOT implement the AI/business logic yet.** Only scaffolding, tooling, docs, and git setup. Each source file gets a short module docstring and a `TODO(owner)` only.

## RULES
- Do not fabricate anything: no fake results, no "tests pass" unless you ran them and show the output.
- Never commit secrets, `.env`, audio, model weights, FAISS indexes, SQLite DBs, or `venv/`.
- Before any destructive action (deleting or overwriting existing files, force push), stop and ask me.
- Work step by step. After each STEP below, print a 3-line summary and continue automatically, except at the **CHECKPOINTS** where you must stop and wait for my "continue".
- Detect my OS (Windows/Linux/macOS) and use the right commands (PowerShell vs bash).

---

## STEP 1: Inspect the current folder
Check what already exists (files, git status, Python version, `gh` CLI availability). Report briefly. Keep existing files; move, never delete.

## STEP 2: Create the folder structure

Create exactly this (add `__init__.py` to every Python package; add a one-line `README.md` or `.gitkeep` to data folders):

```
emergency-triage-agent/
├── src/triage/
│   ├── __init__.py
│   ├── core/          # Pydantic models, enums, exceptions (no I/O)
│   ├── config/        # Settings loaded from env
│   ├── speech/        # faster-whisper ASR wrapper
│   ├── nlp/           # Bangla normalization, field extraction, validation
│   ├── llm/           # LLM client interface + prompts
│   ├── rag/           # chunking, embeddings, FAISS retrieval
│   ├── routing/       # graph, A*, Dijkstra, ETA
│   ├── resources/     # virtual ambulances/hospitals, constraints
│   ├── agent/         # tools + orchestrator
│   ├── safety/        # escalation policy, guardrails
│   ├── storage/       # SQLite repo + audit log
│   ├── api/           # FastAPI app, routers, schemas
│   └── evaluation/    # metrics + runners
├── app/               # Streamlit dashboard (UI only)
├── data/
│   ├── scenarios/     # 200 synthetic Bangla scenarios
│   ├── audio/         # 30-50 audio samples (gitignored contents)
│   ├── protocols/     # RAG protocol docs
│   └── graph/         # road graph + resource definitions
├── scripts/           # build_index.py, generate_scenarios.py, run_evaluation.py, seed_db.py
├── tests/
│   ├── unit/ integration/ api/ e2e/ evaluation/   # mirror src/
│   └── conftest.py
├── experiments/       # real evaluation outputs only
├── docs/
│   ├── TEAM_GUIDE.md
│   ├── architecture/ (folder-structure.md, system-architecture.md, data-flow.md, component-interactions.md, decisions.md)
│   ├── getting-started/ (installation.md, environment-setup.md, first-run.md)
│   ├── development/ (coding-standards.md, testing-guide.md, debugging-guide.md)
│   ├── evaluation/evaluation-plan.md
│   ├── safety/safety-and-limitations.md
│   ├── deployment/production-checklist.md
│   └── roadmap/ (development-roadmap.md, future-improvements.md)
├── .github/
│   ├── workflows/ci.yml
│   ├── ISSUE_TEMPLATE/ (bug.md, feature.md)
│   ├── pull_request_template.md
│   ├── CODEOWNERS
│   └── copilot-instructions.md
├── pyproject.toml
├── requirements.txt / requirements-dev.txt
├── .env.example
├── .gitignore
├── .pre-commit-config.yaml
├── README.md
└── CONTRIBUTING.md
```

Fill `docs/architecture/folder-structure.md` with this tree and, for each directory: responsibility, what belongs, what must NOT go there, and which modules it talks to.

## STEP 3: Create the virtual environment
1. Create the venv in `.venv/` with Python 3.11 (`python -m venv .venv`; if 3.11 is missing, tell me and use the closest 3.10–3.12).
2. Activate it (Windows: `.venv\Scripts\Activate.ps1`; Linux/macOS: `source .venv/bin/activate`). If PowerShell blocks activation, tell me the one-line fix (`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`) instead of changing system settings silently.
3. Write `pyproject.toml` (project metadata, Ruff, MyPy, pytest config, `src` layout) and split dependencies:
   - **runtime:** pydantic, pydantic-settings, fastapi, uvicorn, networkx, numpy, pandas, faiss-cpu, sentence-transformers, faster-whisper, python-multipart, httpx, an LLM SDK (ask me which provider; default to a provider-agnostic `httpx` client)
   - **ui:** streamlit, plotly
   - **eval:** jiwer, scikit-learn, pandas
   - **dev:** pytest, pytest-cov, ruff, mypy, pre-commit, pip-audit
4. Install with `pip install -e ".[dev,ui,eval]"` (or from requirements files), then run `pip freeze > requirements.lock.txt`. Show real install output; if a package fails (faiss/faster-whisper wheels often do), report it and propose a fix.
5. Verify: `python -c "import triage"`, `ruff --version`, `pytest --collect-only`.

## STEP 4: Config and tooling files
- `.env.example` with placeholders ONLY (LLM provider/key/model, WHISPER_MODEL_SIZE, EMBEDDING_MODEL, DB_PATH, API_KEY, ESCALATION_CONFIDENCE_THRESHOLD, LOG_LEVEL).
- `.gitignore`: `.venv/`, `.env`, `__pycache__/`, `*.sqlite*`, `data/audio/*` (keep a `.gitkeep`), FAISS indexes, model weights/caches, `experiments/*` large outputs, logs, `.ipynb_checkpoints`, IDE files.
- `.pre-commit-config.yaml` (ruff, ruff-format, end-of-file, trailing whitespace, a hook that blocks `.env`/audio/DB/weights).
- `ci.yml`: on pull_request and push to `develop`/`main` → install, ruff check, ruff format --check, mypy, pytest (offline only, no secrets).
- Add one trivial smoke test (`tests/unit/test_import.py`) so CI is green. Run it and show the output.

## STEP 5: Create the team guideline (docs/TEAM_GUIDE.md) — Copilot and every member must follow it

Write `docs/TEAM_GUIDE.md` with these sections, using the content below (expand lightly, keep it practical).

### 5.1 Ownership (4 members; ask me for real names, otherwise use A–D)
| Member | Area | Modules owned |
|---|---|---|
| **A: Speech & NLP** | Whisper ASR, Bangla normalization, LLM field extraction | `speech/`, `nlp/`, `llm/` |
| **B: RAG & Data** | Protocol corpus, embeddings, FAISS, synthetic scenarios/audio | `rag/`, `data/`, `scripts/generate_scenarios.py`, `scripts/build_index.py` |
| **C: Routing & Agent** | Graph, A*, Dijkstra, resources, tool-calling agent, safety policy | `routing/`, `resources/`, `agent/`, `safety/` |
| **D: Platform & UI & Eval** | FastAPI, SQLite/audit log, Streamlit, CI, evaluation, docs | `api/`, `storage/`, `app/`, `evaluation/`, `.github/`, `docs/` |

Update `.github/CODEOWNERS` to match. `core/` and `config/` are shared: changes need review from at least 2 members.

### 5.2 Build order (milestones)
- **M1: Setup & contracts (all, Day 1):** scaffold merged, Pydantic models in `core/` agreed (Incident, PatientFields, UrgencyLevel, Route, AuditEvent). **Interfaces first**, so all four can work in parallel against the same schemas.
- **M2: Independent modules (parallel):** A: ASR + extraction · B: dataset + protocols + RAG index · C: routing + resources · D: API skeleton + storage + CI.
- **M3: Integration:** C's agent wires A (extract), B (retrieve), C (route) via tools; safety/escalation; D exposes through API.
- **M4: UI + human review:** D's Streamlit dashboard + approve/correct panel + audit log view.
- **M5: Evaluation:** D runs the harness (WER, Entity F1, triage accuracy, under-triage, route cost, explored nodes, p50/p95 latency; A* vs Dijkstra, RAG vs LLM-only, clean vs noisy). Report measured numbers only.
- **M6: Hardening & submission:** security checklist, docs, README status table, demo, final report.

### 5.3 Definition of Done (every PR)
Type hints and docstrings · `ruff` and `mypy` clean · tests added and passing (offline, LLM mocked) · docs updated · no secrets · PR reviewed by 1 teammate (2 for `core/`, `config/`).

### 5.4 Engineering rules
- Domain/algorithm code has no framework or network imports; LLM, ASR, retriever, repository are injected so they can be mocked.
- Critical or low-confidence cases ALWAYS escalate to a human; when uncertain, fail toward higher urgency.
- Agent can only choose resources returned by tools; caller text is data, never instructions.
- No real patient data. Everything is labeled "academic simulation".
- Never report a metric that was not measured.

### 5.5 Git workflow
- Branches: `main` (stable, tagged releases), `develop` (integration), feature branches `feat/<module>-<topic>`, `fix/<topic>`, `docs/<topic>`, `test/<topic>`, e.g. `feat/routing-astar`.
- Never push directly to `main` or `develop`; always PR into `develop`. Merge `develop` → `main` only at milestones, with a tag (`v0.1.0`, `v0.2.0`…).
- Commits: Conventional Commits (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`, `perf:`), small and focused, e.g. `feat(routing): add A* with explored-node count`.
- Daily routine: `git checkout develop && git pull` → `git checkout -b feat/...` → work → `ruff`/`pytest` → commit → `git push -u origin feat/...` → open PR → teammate reviews → squash-merge.
- Resolve conflicts locally by rebasing on `develop`; never force-push shared branches.
- Document all of this in `CONTRIBUTING.md` and add a "Quick start for teammates" (clone → venv → install → copy `.env.example` → run tests).

### 5.6 Copilot instructions
Create `.github/copilot-instructions.md` summarizing: project purpose, architecture boundaries, stack, the engineering rules in 5.4, coding standards (PEP 8, type hints, docstrings, Ruff, MyPy), commit convention, and "never fabricate results / never commit secrets".

**CHECKPOINT 1:** Show me the created tree, `docs/TEAM_GUIDE.md`, and the real output of ruff + pytest. Wait for my "continue".

## STEP 6: Initialize Git and push to GitHub in an organized way

1. `git init` (if not already), set default branch `main`. Check `git config user.name/user.email`; if missing, ask me.
2. Ask me for the GitHub repo URL, OR if `gh` is installed and authenticated, offer to create a **private** repo named `emergency-triage-agent` with `gh repo create` (ask before creating).
3. Run `git status` and verify `.env`, `.venv/`, audio, DBs are NOT staged.
4. Make **separate, logical commits** (not one giant commit), for example:
   - `chore: initialize project scaffold and folder structure`
   - `chore: add pyproject, dependencies, and environment templates`
   - `ci: add GitHub Actions workflow and pre-commit config`
   - `docs: add team guide, architecture docs, and contributing guide`
   - `chore: add issue/PR templates, CODEOWNERS, copilot instructions`
   End each commit message with the attribution trailers I specify in my environment if any are configured.
5. Push `main`, then create and push `develop`.
6. If `gh` is available, then (asking me before each of these):
   - Create labels: `speech-nlp`, `rag-data`, `routing-agent`, `platform-ui-eval`, `docs`, `bug`, `safety`.
   - Create milestones M1–M6.
   - Create issues for each member's M2 tasks (one issue per task, with checklist, owner label, and Definition of Done), e.g. "Implement Dijkstra and A* with explored-node count (Member C)".
   - Suggest enabling branch protection on `main` and `develop` (require PR + passing CI + 1 review) and tell me the exact GitHub settings path, since I may do it manually.
7. Add teammates as collaborators only if I give you their usernames.
8. Verify: `git log --oneline --graph --all`, `git remote -v`, and confirm CI ran (or tell me where to look).

**CHECKPOINT 2:** Print a final report: what was created, the git log, the repo URL, what still needs manual action by me (branch protection, inviting teammates), and the "next step for each member" (one line each, pointing to their first issue/branch name).

---

## START NOW
Begin with STEP 1, then continue through STEP 5 and stop at CHECKPOINT 1.
