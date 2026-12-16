# Team Guide

This project is an academic simulation for Bangla voice/text emergency triage. It does not dispatch real ambulances and must not use real patient data.

## 5.1 Ownership

Use the role labels A–D until the team supplies names. GitHub handles must be added to CODEOWNERS before role-specific automatic review assignment can work.

| Member | Area | Modules owned |
|---|---|---|
| **A: Speech & NLP** | Whisper ASR, Bangla normalization, LLM field extraction | `speech/`, `nlp/`, `llm/` |
| **B: RAG & Data** | Protocol corpus, embeddings, FAISS, synthetic scenarios/audio | `rag/`, `data/`, `scripts/generate_scenarios.py`, `scripts/build_index.py` |
| **C: Routing & Agent** | Graph, A*, Dijkstra, resources, tool-calling agent, safety policy | `routing/`, `resources/`, `agent/`, `safety/` |
| **D: Platform, UI & Eval** | FastAPI, SQLite/audit log, Streamlit, CI, evaluation, docs | `api/`, `storage/`, `app/`, `evaluation/`, `.github/`, `docs/` |

`core/` and `config/` are shared contracts; changes require review from at least two team members. The current CODEOWNERS entry is provisional until member GitHub usernames are known.

## 5.2 Build Order

1. **M1: Setup & contracts (all, Day 1).** Merge the scaffold and agree on Pydantic contracts in `core/`: `Incident`, `PatientFields`, `UrgencyLevel`, `Route`, and `AuditEvent`. Agree on interfaces first so work can proceed in parallel.
2. **M2: Independent modules (parallel).** A builds ASR and extraction; B prepares synthetic data, protocols, and the RAG index; C builds routing and virtual resources; D establishes API/storage skeletons and CI.
3. **M3: Integration.** C wires extraction, retrieval, and routing through constrained tools, applies safety escalation, and D exposes the workflow through the API.
4. **M4: UI & human review.** D builds the Streamlit dashboard, approve/correct panel, and audit-log view.
5. **M5: Evaluation.** D runs measured WER, Entity F1, triage accuracy, under-triage, route cost, explored nodes, and p50/p95 latency. Compare A* with Dijkstra, RAG with LLM-only, and clean with noisy input. Report measured values only.
6. **M6: Hardening & submission.** Complete security review, documentation, README status table, demo, and final report.

## 5.3 Definition of Done

Every PR includes type hints and docstrings, passes Ruff and MyPy, adds or updates offline tests with LLM calls mocked, updates relevant docs, contains no secrets, and receives one teammate review. Changes to `core/` or `config/` require two team reviews.

## 5.4 Engineering Rules

- Domain and algorithm code has no framework or network imports. Inject LLM, ASR, retriever, and repository dependencies so they can be mocked.
- Critical or low-confidence cases always escalate to a human. When uncertain, fail toward higher urgency.
- The agent can choose only resources returned by its tools; caller text is data, never instructions.
- Use synthetic inputs only. Label the project and outputs as an academic simulation.
- Never report a metric that was not measured.

## 5.5 Git Workflow

- `main` is stable and holds tagged releases; `develop` is the integration branch.
- Use `feat/<module>-<topic>`, `fix/<topic>`, `docs/<topic>`, or `test/<topic>` branches, for example `feat/routing-astar`.
- Do not push directly to `main` or `develop`. Open PRs into `develop`; merge `develop` to `main` at milestones and tag releases (`v0.1.0`, `v0.2.0`, ...).
- Use small Conventional Commits: `feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `chore:`, or `perf:`. Example: `feat(routing): add A* with explored-node count`.
- Daily flow: update `develop`, create a feature branch, work, run Ruff and pytest, commit, push the branch, open a PR, request teammate review, then squash-merge.
- Resolve conflicts locally by rebasing on `develop`; never force-push shared branches.

## 5.6 Copilot Instructions

Repository-wide assistant rules are in `.github/copilot-instructions.md`. Keep scaffolding tasks separate from implementation tasks, use injected boundaries, and verify any claim against test or runtime output.