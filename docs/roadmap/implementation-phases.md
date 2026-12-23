# Ten-Phase Implementation Roadmap

> **Note:** The canonical, expanded ten-phase roadmap is
> [../05_DEVELOPMENT_ROADMAP.md](../05_DEVELOPMENT_ROADMAP.md) (with tasks, owners,
> hours, inputs/outputs and completion criteria). This earlier shorter version is
> retained for history and is aligned with it. Neither document claims the listed
> outputs already exist.

This is a learning/build plan, not a claim that the listed outputs exist. Keep all data synthetic. Every phase should produce a reviewed artifact and offline tests before integration.

## Phase 1 — Prerequisites and Fundamentals

**Learn:** Python functions/classes/modules, lists/dicts/JSON, file handling, graphs/nodes/weighted edges, heaps, Big-O, vectors/cosine, client-server/REST, LLM versus embedding model. **Tools:** Python tutorial, A* resource, paper sketches. **Steps:** (1) trace one synthetic input by hand; (2) implement tiny adjacency-list and heap exercises in scratch/tests; (3) calculate cosine similarity and a small WER example; (4) explain which steps are probabilistic versus deterministic. **Output:** reviewed concept map and hand-worked examples. **Test:** peer checks calculations and graph paths. **Common mistakes:** conflating LLM and embeddings; inventing unknown fields; assuming A* always beats Dijkstra. **Done:** team can explain contracts, priorities, and limitations. **Depends on:** none.

## Phase 2 — Environment and Collaboration Setup

**Learn:** VS Code, Python venv/pip, Git branches/PRs, environment variables. **Tools:** Python 3.11 recommended (metadata allows 3.10–3.12), `.env.example`, Ruff, MyPy, pytest. **Steps:** create venv; install `-e ".[dev,ui,eval]"`; copy the example env file locally; verify imports and test command; inspect ignored/staged files. **Output:** reproducible local environment and documented setup. **Test:** `ruff check .`, `ruff format --check .`, `mypy`, `pytest`; never stage `.env`. **Common mistakes:** global pip install, committing model/data artifacts, mixing platform activation commands. **Done:** each teammate can reproduce checks. **Depends on:** Phase 1.

## Phase 3 — Architecture and Contracts

**Learn:** modular design, dependency injection, Pydantic, API/domain boundaries, UML/DFD. **Tools:** `src/triage/core`, Mermaid, Pydantic. **Steps:** agree fields/enums/errors; define case, patient fields, route, resources, recommendation, review/audit models; define protocol interfaces; review import boundaries; capture state/workflow diagrams. **Output:** versioned contracts and architecture review. **Test:** schema validation and serialization tests; package imports without network/model services. **Common mistakes:** business logic in API/UI; shared contracts changing without review; nullable fields assigned fabricated defaults. **Done:** module owners agree on request/response semantics. **Depends on:** Phase 2.

## Phase 4 — Database and Synthetic Data

**Learn:** relational normalization, SQL keys/constraints, JSON/CSV, validation, train/test leakage, synthetic data generation. **Tools:** SQLite, Pydantic, JSONL/CSV, deterministic seeds. **Steps:** create schema/migrations; generate about 200 synthetic text cases; separately target 30–50 audio samples only if synthetic provenance is established; generate 5–10 ambulances, 3–5 hospitals, graph, and reference corpus; split by template family; validate labels and references. **Output:** versioned fixtures and database initialization scripts. **Test:** schema constraints, duplicate/leakage checks, no personal data, foreign-key checks. **Common mistakes:** using real call examples; near duplicates across train/test; reporting targets as generated counts. **Done:** reproducible data manifest and held-out split exist. **Depends on:** Phase 3.

## Phase 5 — Backend and Storage

**Learn:** FastAPI, HTTP methods/status codes, Pydantic request/response models, exception handling, SQLite transactions. **Tools:** FastAPI/Uvicorn, HTTPX tests, SQLite. **Steps:** implement app factory/dependency injection; add text/audio/resource/case routes; validate uploads; build repositories and audit events; add review state transitions; use safe error envelope and request IDs. **Output:** local API and OpenAPI docs. **Test:** API tests with injected fake adapters and temporary DB; malformed upload and state conflict cases. **Common mistakes:** endpoint calls LLM directly; raw exception leaks; unbounded upload; SQL string interpolation. **Done:** contract tests pass offline and API never approves itself. **Depends on:** Phase 3–4.

## Phase 6 — Streamlit Frontend

**Learn:** Streamlit forms, session state, upload, tables, API requests, charts. **Tools:** Streamlit, HTTPX, Plotly; map library only if useful. **Steps:** implement six documented pages; define loading/empty/error states; show academic banner persistently; permit transcript/field correction; implement approval/rejection; show only measured evaluation results. **Output:** local operator dashboard. **Test:** manual workflow plus API-failure and no-data UI checks. **Common mistakes:** presenting mock values as measured; losing user edits on rerun; duplicating domain logic in UI. **Done:** all six pages handle empty/error/loading and use API contracts. **Depends on:** Phase 5.

## Phase 7 — AI and Deterministic Algorithms

**Learn:** faster-whisper inference, structured extraction, embeddings, FAISS, RAG, heaps, A*, Dijkstra, constraint filtering, tool calling, safety rules. **Tools:** declared libraries; provider/model selection is TBD. **Steps:** build injected adapters; start with regex baseline and null-preserving contracts; implement custom A*/Dijkstra and compare to NetworkX; add vector index plus source metadata; define allowlisted structured tools; add deterministic safety checks. **Output:** separately testable modules and fixtures. **Test:** golden transcripts, malformed outputs, retrieval citations, path-cost equivalence, resource/hospital edge cases, prompt injection. **Common mistakes:** claiming Whisper training; using model output for routes; ungrounded heuristic; trusting retrieved text. **Done:** each module meets contract and tests without live services by default. **Depends on:** Phase 3–4.

## Phase 8 — Integration

**Learn:** API dependency injection, contracts, async/timeouts, error propagation, end-to-end traces. **Tools:** FastAPI TestClient/HTTPX, synthetic fixtures, correlation IDs. **Steps:** wire UI to API; wire agent only to tools; compose case workflow; persist state transitions; map typed failures; confirm audit events; keep provider calls mocked in CI. **Output:** one complete offline synthetic workflow. **Test:** Bangla text -> fields -> retrieval -> filters/routes -> pending review -> decision -> audit. **Common mistakes:** hidden network tests; stale UI state; UI bypassing safety gate. **Done:** full workflow runs with deterministic fakes. **Depends on:** Phases 5–7.

## Phase 9 — Testing, Safety, and Evaluation

**Learn:** unit/integration/e2e design, WER, entity matching, class imbalance, route benchmarking, latency percentiles, reproducibility. **Tools:** pytest, JiWER, scikit-learn, Plotly. **Steps:** lock held-out split; define normalization/matching before running; compare A*/Dijkstra, retrieval/LLM-only, clean/noisy audio, regex/LLM extraction; record environment and model versions; count safety failures as explicit invariants. **Output:** reproducible evaluation report and raw summaries. **Test:** hand-calculated metric fixtures, seeded reruns, failure injection. **Common mistakes:** tune on test set; report accuracy without denominators; treat synthetic triage agreement as clinical validity; omit hardware. **Done:** every reported result maps to executable data/config; no fake or unsupported metrics. **Depends on:** Phases 4 and 8.

## Phase 10 — Deployment and Academic Submission

**Learn:** local process configuration, model caching, API/UI process lifecycle, logs, reproducible reports, presentation/viva. **Tools:** local Python, FastAPI/Uvicorn, Streamlit, SQLite, local FAISS; no Docker/Kubernetes required initially. **Steps:** document environment; verify local-only start scripts; define size/timeout limits; document DB/index rebuild/backup behavior; run sensitivity checks; produce architecture/report/slides; label every demo synthetic. **Output:** reproducible local demo and submission materials. **Test:** clean-environment installation and complete demonstration; no secrets/artifacts in Git. **Common mistakes:** assuming local demo is production-ready; unreviewed deployment; committing database/index/audio. **Done:** another student can reproduce the demo and explain limitations. **Depends on:** Phases 1–9.

## Rough Effort Planning

| Work area | Approximate combined person-hours |
|---|---:|
| Planning and setup | 1–2 |
| Dataset | 3–5 |
| Speech recognition | 2–4 |
| Information extraction | 2–4 |
| RAG | 4–6 |
| Route optimization | 4–6 |
| Hospital recommendation | 2–3 |
| Agent integration | 4–6 |
| Safety guardrails | 2–3 |
| Evaluation harness | 5–8 |
| Backend and dashboard | 4–6 |
| Testing and documentation | 4–6 |
| **Approximate total** | **37–59** |

These are rough combined team person-hours from an initial four-member planning estimate, not guaranteed deadlines or elapsed calendar time. Learning, integration, model setup, and debugging may increase effort. See [team milestones](../TEAM_GUIDE.md) for role ownership.