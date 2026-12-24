# Project Documentation Index

This directory is the complete development guideline for the **Multimodal Emergency
Triage Agent**, an academic simulation. Documents describe the intended full system
and are explicit about what is implemented in the repository today, what is a
proposal, and what is out of scope.

> **Academic simulation only.** No diagnosis, no real dispatch, no real patient data,
> no clinical validation. Every recommendation requires human review.

## Reading Order

| # | Document | Primary audience |
|---|---|---|
| 01 | [Project Overview](01_PROJECT_OVERVIEW.md) | Everyone |
| 02 | [Requirements](02_REQUIREMENTS.md) | Everyone |
| 03 | [System Architecture](03_SYSTEM_ARCHITECTURE.md) | Everyone |
| 04 | [Technology Stack](04_TECHNOLOGY_STACK.md) | Everyone |
| 05 | [Development Roadmap](05_DEVELOPMENT_ROADMAP.md) | Everyone |
| 06 | [Team Work Plan](06_TEAM_WORK_PLAN.md) | Everyone |
| 07 | [Database Design](07_DATABASE_DESIGN.md) | Member 1 |
| 08 | [Dataset Design](08_DATASET_DESIGN.md) | Members 1, 2, 3, 4 |
| 09 | [ASR Implementation](09_ASR_IMPLEMENTATION.md) | Member 2 |
| 10 | [NLP Extraction](10_NLP_EXTRACTION.md) | Member 2 |
| 11 | [RAG Implementation](11_RAG_IMPLEMENTATION.md) | Member 3 |
| 12 | [Algorithm Design](12_ALGORITHM_DESIGN.md) | Member 4 |
| 13 | [AI Agent Design](13_AI_AGENT_DESIGN.md) | Member 3 |
| 14 | [Safety Engineering](14_SAFETY_ENGINEERING.md) | Member 3, everyone |
| 15 | [Backend API Design](15_BACKEND_API_DESIGN.md) | Member 1 |
| 16 | [Frontend Design](16_FRONTEND_DESIGN.md) | Member 4 |
| 17 | [Testing and Evaluation](17_TESTING_AND_EVALUATION.md) | Everyone |
| 18 | [Integration Guide](18_INTEGRATION_GUIDE.md) | Everyone |
| 19 | [Deployment Guide](19_DEPLOYMENT_GUIDE.md) | Everyone |
| 20 | [Viva Preparation](20_VIVA_PREPARATION.md) | Everyone |
| 21 | [Member 1 Guide](21_TEAM_MEMBER_1_GUIDE.md) | Member 1 |
| 22 | [Member 2 Guide](22_TEAM_MEMBER_2_GUIDE.md) | Member 2 |
| 23 | [Member 3 Guide](23_TEAM_MEMBER_3_GUIDE.md) | Member 3 |
| 24 | [Member 4 Guide](24_TEAM_MEMBER_4_GUIDE.md) | Member 4 |

## Companion Documents

- [Interface Agreement](INTERFACE_AGREEMENT.md) - shared contracts before coding.
- [Git Workflow](GIT_WORKFLOW.md) - branches, commits, PRs, merge order.
- [Learning Resources](LEARNING_RESOURCES.md) - official links and study order.
- [Glossary](GLOSSARY.md) - terminology used across modules.
- [Project Status](project-status.md) - what actually exists in code.
- [Team Guide](TEAM_GUIDE.md) - earlier role labels and milestones.
- [Member 1 Initial Assessment](TEAM_MEMBER_1_INITIAL_ASSESSMENT.md)
- [Member 1 Phase Mapping and Subtask Roadmap](TEAM_MEMBER_1_PHASE_MAPPING.md)
- [Member 1 Completion Summary, Routes and Usage](TEAM_MEMBER_1_README.md)
- [Member 1 Viva and Release Notes](TEAM_MEMBER_1_VIVA_AND_RELEASE.md)
- [Member 1 Final Release Checklist](TEAM_MEMBER_1_RELEASE_CHECKLIST.md)
- [Repository README](../README.md) - entry point for the whole project.

## Repository Reality vs. Target Architecture

The repository currently contains two things that must not be confused:

1. **Visual MVP (Stage 1) in `visual-mvp/`** - a working, self-contained Streamlit
   prototype with deterministic keyword extraction, simulated routing and
   recommendation, and illustrative (not measured) evaluation values. It is
   deployable on Streamlit Community Cloud and does not use the backend scaffold.
2. **Full-system scaffold in `src/triage/`, `app/`, `scripts/`, `tests/`** - package
   boundaries, dependency metadata, CI configuration, and placeholder files. No
   ASR, RAG, A*/Dijkstra, agent, FastAPI route, SQLite repository, or evaluation
   harness is implemented there yet.

The 24 documents describe the target full system. They use the repository's
`src/triage/` layout as the canonical layout and map the alternative module names
from the project brief (for example `backend/`, `algorithms/`, `ai/`, `frontend/`)
onto it. See [System Architecture](03_SYSTEM_ARCHITECTURE.md#path-mapping) for the
mapping table.
