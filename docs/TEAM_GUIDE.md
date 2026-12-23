# Team Guide

This project is an academic simulation for Bangla voice/text emergency triage. It
does not dispatch real ambulances and must not use real patient data.

> This guide has been aligned with the canonical four-member work plan in
> [06_TEAM_WORK_PLAN.md](06_TEAM_WORK_PLAN.md), the
> [Interface Agreement](INTERFACE_AGREEMENT.md), and the individual guides
> [Member 1](21_TEAM_MEMBER_1_GUIDE.md) through
> [Member 4](24_TEAM_MEMBER_4_GUIDE.md). Earlier role labels A-D are superseded.

## Ownership

Team names and GitHub handles are placeholders until the team supplies them. Add
handles to `.github/CODEOWNERS` before relying on automatic review assignment.

| Member | Role | Modules owned |
|---|---|---|
| **Member 1** | System Architecture, Backend, Database and Data Engineering | `api/`, `storage/`, `config/`, `core/` (shared), `scripts/seed_db.py`, `scripts/validate_data.py` |
| **Member 2** | Speech Recognition, NLP and Patient Information Extraction | `speech/`, `nlp/`, `llm/`, ASR/extraction metric modules, `data/scenarios/`, `data/audio/` |
| **Member 3** | RAG, AI Agent, Protocol Retrieval and Safety Engineering | `rag/`, `agent/`, `safety/`, `data/protocols/`, `scripts/build_index.py`, retrieval/agent metric modules |
| **Member 4** | Algorithms, Resource Optimization, Frontend and Evaluation Integration | `routing/`, `resources/`, `app/`, `data/graph/`, evaluation runner, `scripts/run_evaluation.py` |

`core/` and `config/` are shared contracts; changes require review from at least two
team members. `app/` (full dashboard) is owned by Member 4 and calls the API owned by
Member 1. The Stage 1 `visual-mvp/` is a separate self-contained prototype.

## Build Order

1. **M1: Setup and contracts (all).** Ratify `core/` models and service protocols in
   [INTERFACE_AGREEMENT.md](INTERFACE_AGREEMENT.md) before parallel coding.
2. **M2: Independent modules (parallel).** M2 builds ASR/NLP and dataset; M3 builds
   protocol corpus/RAG and tool schemas; M4 builds graph/resources and dashboard
   client; M1 builds storage and API skeleton with fakes.
3. **M3: Integration.** M3 wires extractor, retriever, routing/resources and safety
   through the orchestrator; M1 exposes endpoints; M4 connects the UI.
4. **M4: Human review.** Approve/reject flow, transcript/field edits, audit view.
5. **M5: Evaluation.** Run defined experiments on the frozen held-out split; report
   only measured values.
6. **M6: Hardening and submission.** Security review, docs audit, demo, viva.

## Definition of Done

Every PR includes type hints and docstrings, passes Ruff, Ruff format check, MyPy and
offline pytest, adds/updates tests with mocks, updates relevant docs, contains no
secrets/artifacts, and receives one teammate review (two for `core/` and `config/`).

## Engineering Rules

- Domain and algorithm code has no framework, network, or DB imports. Inject LLM,
  ASR, retriever, and repository dependencies so they can be mocked.
- Critical, incomplete, or low-confidence cases always escalate to a human. When
  uncertain, fail toward review and toward showing unknowns.
- The agent can choose only resources returned by tools; caller text and retrieved
  documents are data, never instructions.
- The LLM never decides route costs, availability, eligibility, safety outcomes, or
  approval.
- Use synthetic inputs only. Label the project and outputs as an academic
  simulation.
- Never report a metric that was not measured. `visual-mvp/` evaluation numbers are
  illustrative demo values, not results.

## Git Workflow

See [GIT_WORKFLOW.md](GIT_WORKFLOW.md) for exact commands. Summary: `main` stable;
`salman` is the existing documentation/integration branch in this repository; use
`feat/<module>-<topic>`, `fix/<topic>`, `docs/<topic>`, or `test/<topic>` branches.
Small Conventional Commits; PRs with review and passing CI; do not force-push shared
branches; resolve conflicts by rebasing personal feature branches on the target and
rerunning checks.
