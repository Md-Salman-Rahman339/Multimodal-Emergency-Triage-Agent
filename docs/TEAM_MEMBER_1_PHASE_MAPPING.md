# Team Member 1 - Phase Mapping and Subtask Roadmap

**Project:** Multimodal Emergency Triage Agent (academic simulation)
**Member:** 1 - System Architecture, Backend, Database and Data Engineering
**Developer:** Md. Salman Rohoman Nayeem
**Primary branch:** `salman`

This document maps the ten overall project phases in
[`05_DEVELOPMENT_ROADMAP.md`](05_DEVELOPMENT_ROADMAP.md) to Member 1's ownership,
contribution and support responsibilities. It also records the 13 required
Team Member 1 subtasks, their dependencies, estimated effort and verification
criteria.

> Planning estimates are ranges from the existing project documents, not measured
> effort. A phase is complete only when its deliverables exist and were verified by
> tests or documented inspection.

## 1. Ownership Boundary for Member 1

Member 1 primarily owns:

- `src/triage/api/` - FastAPI app factory, dependencies, errors, transport schemas,
  routers.
- `src/triage/storage/` - SQLite schema, connection/transaction helpers,
  repositories, audit storage.
- `src/triage/config/` - validated environment settings.
- `src/triage/core/` - shared enums, Pydantic contracts and domain exceptions
  (shared ownership, two reviews for changes).
- Synthetic data validation and database seeding (`scripts/validate_data.py`,
  `scripts/seed_db.py`).
- Backend documentation: `docs/TEAM_MEMBER_1_INITIAL_ASSESSMENT.md`,
  `docs/TEAM_MEMBER_1_PHASE_MAPPING.md`, `docs/07_DATABASE_DESIGN.md`,
  `docs/15_BACKEND_API_DESIGN.md`, and co-maintenance of
  `docs/03_SYSTEM_ARCHITECTURE.md`, `docs/INTERFACE_AGREEMENT.md`, and
  `docs/18_INTEGRATION_GUIDE.md` as needed.

Member 1 does not independently own ASR/NLP extraction (Member 2), RAG/agent/safety
(Member 3), or routing/resources/dashboard/evaluation runner (Member 4). Member 1
provides contracts, persistence and API integration points and tests these with
fakes where the other modules are not yet available.

## 2. Ten-Phase Mapping

| Phase | Phase meaning | Member 1 responsibility | Other members | Dependencies | Member 1 deliverables | Verification |
|---|---|---|---|---|---|---|
| 1. Requirement Analysis and System Design | Agree scope, requirements, architecture, diagrams and contracts before coding | **Primary owner**: finalize architecture, path mapping, component interactions, DFD/sequence/ERD documentation, shared contract proposal, interface agreement maintenance | M2 drafts extraction/ASR semantics; M3 drafts RAG/agent/tool/safety contracts; M4 drafts routing/resource/UI contracts; all review | None | `03_SYSTEM_ARCHITECTURE.md`, `07_DATABASE_DESIGN.md`, `15_BACKEND_API_DESIGN.md`, `INTERFACE_AGREEMENT.md`, `TEAM_MEMBER_1_INITIAL_ASSESSMENT.md`, `TEAM_MEMBER_1_PHASE_MAPPING.md`; M1-01 | Documentation review against requirements; diagrams consistent with contract models; team ratification |
| 2. Environment and Project Setup | Reproducible local Python environment, dependencies, tooling and Git workflow | **Primary owner / contributor**: confirm supported Python environment, install editable package, run Ruff/format/MyPy/pytest baseline, keep branch `salman` aligned | All members run the same setup on their machines | Phase 1 | Working local environment instructions; baseline check evidence; no tracked environment artifacts | `ruff check .`, `ruff format --check .`, `mypy`, offline `pytest` pass in a supported Python 3.11/3.12 environment |
| 3. Dataset and Database Development | Synthetic datasets, SQLite schema, repositories, seeding and validation | **Primary owner** for schema/DDL, DB helpers, repositories, audit storage, `seed_db.py`, `validate_data.py`; **consumer** of datasets from M2/M3/M4 | M2 text/audio data and labels; M3 protocol corpus/provenance; M4 graph/resources | Phase 2; agreed fixture formats | `storage/schema.sql`, `storage/db.py`, `storage/repository.py`, `storage/audit.py`, `scripts/seed_db.py`, `scripts/validate_data.py`; M1-04, M1-05, M1-06 | Schema initializes idempotently on an empty temp DB; FK/CHECK constraints hold; seed is reproducible; validation fails clearly on bad synthetic fixtures |
| 4. ASR and NLP Development | Bangla audio transcription and structured field extraction | **Backend integration support**: provide contracts (`TranscriptResult`, `PatientFields`), storage for transcripts/fields, API endpoints for audio upload, transcript edit and field correction; validate boundary inputs | M2 owns `speech/`, `nlp/`, `llm/`, models and extraction metrics | Phases 2-3; shared contracts | Shared models and protocol definitions; API routes in `routes/emergency.py`; persistence in repository | Contract tests; API tests with fake ASR/extractor; malformed output rejected; unknown fields preserved; no network required |
| 5. RAG and Knowledge Retrieval | Chunk, embed and retrieve approved protocol excerpts with sources | **Shared contract and storage integration**: provide `RetrievedChunk`, protocol document/chunk storage tables and citation persistence; expose sources in case/recommendation responses | M3 owns `rag/`, protocol corpus, embeddings/FAISS, retrieval metrics | Phases 2-3 | Shared models; protocol tables in schema and repositories; API response fields for sources | Schema/repository tests; contract serialization for retrieved chunks; API tests assert source IDs match stored/retrieved records |
| 6. Graph Algorithms and Resource Recommendation | Deterministic A*/Dijkstra routing and ambulance/hospital filtering and ranking | **Shared contract and API integration**: define `RouteResult`, `AmbulanceInfo`, `HospitalInfo`/recommendation models; store routes/recommendations; expose resource listing and recommendation endpoints; enforce invariant that unavailable/ineligible resources cannot be selected | M4 owns `routing/`, `resources/`, graph/resource data, algorithms | Phases 2-3; contract agreement with M4 | Shared models; `routes/resources.py`; DB tables/repos for routes and recommendations | API and repository tests; unavailable/ineligible resource rejection; no lower-cost ineligible resource accepted |
| 7. AI Agent and Safety Engineering | Bounded tool orchestration, deterministic safety rules and human review gate | **API, state management and audit integration**: provide orchestrator service protocol, review state machine enforcement in service layer/storage, append-only ordered audit events, approve/reject endpoints; never let routes auto-approve | M3 owns `agent/`, `safety/`, orchestration and safety rules; M2/M4 provide tool implementations | Phases 4-6; storage/audit and contracts | Orchestrator protocol usage in API; `storage/audit.py`; `routes/reviews.py`, `routes/audit.py`; state transition validation | Invalid state transitions rejected; duplicate decisions rejected; every required audit event recorded/ordered; approval only via review endpoint |
| 8. Backend and Frontend Integration | Runnable API and six-page dashboard connected through HTTP | **Primary owner** of backend: app factory, DI, routers, error envelope, correlation IDs, OpenAPI; **support** M4 for frontend API client and end-to-end workflow | M4 owns `app/` dashboard and UI clients; all members support module integration | Phases 4-7 | `api/main.py`, `api/deps.py`, `api/errors.py`, `api/schemas.py`, `api/routes/*`; API tests and integration test with fakes | Offline API tests pass; OpenAPI matches documented endpoints; full text/audio -> pending review -> approve/reject -> audit workflow passes with fakes and temp DB |
| 9. Frontend, Integration and Evaluation | End-to-end testing, measured evaluation and dashboard results | **Backend integration and API support**: expose evaluation summary endpoint with measured-artifact or empty-state semantics; ensure integration tests use temporary DB/fakes; maintain contracts consumed by evaluation | M4 leads evaluation runner/report/dashboard; M2/M3 provide metric functions and module tests | Phase 8; frozen split and artifacts | `GET /api/evaluation/summary`; API/integration test coverage; contract compatibility for evaluation | Summary returns empty state when no artifacts; returns only measured artifacts when present; no fabricated metrics; backend tests pass offline |
| 10. Documentation, Deployment and Release | Consolidate docs, viva preparation, clean repository and release | **Backend documentation and release support**: keep API/DB docs accurate, document setup/error codes/state transitions, contribute M1 viva material, prepare merge of `salman` into `main` after review | All members finalize their docs, demo and slides; M4 coordinates demo | Phase 9 | Updated `README.md` setup/API notes as needed; `07_DATABASE_DESIGN.md`, `15_BACKEND_API_DESIGN.md`, `03_SYSTEM_ARCHITECTURE.md`; viva notes | Documentation matches implemented routes and code; final Ruff/format/MyPy/pytest run passes; no secrets/artifacts tracked; merge reviewed |

## 3. Thirteen Subtasks

| ID | Subtask | Est. hours | Depends on | Primary deliverables | Acceptance criteria |
|---|---|---:|---|---|---|
| M1-01 | Requirements, Architecture and Documentation | 7-10 | None | Updated architecture docs/diagrams; assessment and phase mapping; integration dependency notes | Documents reviewed; diagrams match contracts; ownership and dependencies explicit; no unverified implementation claims |
| M1-02 | Shared Pydantic Contracts and Tests | 8-10 | M1-01 | `core/enums.py`, `core/models.py`, `core/exceptions.py`; `tests/unit/test_contracts.py` | `extra="forbid"`; age 0-120 handling decided; confidence 0-1; non-empty IDs; unknown/null semantics preserved; serialization round-trip; invalid values rejected; team review |
| M1-03 | Application Configuration and Environment Management | 3-4 | M1-02 | `config/settings.py`; settings tests | `.env` loading; defaults; validation; secrets not shown in repr/logging; overrides tested |
| M1-04 | SQLite Schema, Database Helpers and Seeding | 10-14 | M1-02, confirmed fixtures | `storage/schema.sql`, `storage/db.py`, `scripts/seed_db.py`; tests | Fresh DB initializes idempotently; foreign keys enforced; constraints/indexes verified; transactions; reproducible seed; no committed DB/secrets |
| M1-05 | Repository Layer and Audit Logging | 8-10 | M1-04 | `storage/repository.py`, `storage/audit.py`; tests | Parameterized SQL only; CRUD round-trips; review state transitions guarded; per-case audit sequence unique and ordered; append-only behavior |
| M1-06 | Synthetic Dataset Validation | 5-7 | Agreed fixture formats from M2/M3/M4 | `scripts/validate_data.py`; validation tests | Validates JSONL scenarios, CSVs, graph connectivity, protocol provenance, prohibited PII patterns; clear error messages; works with documented fixtures |
| M1-07 | FastAPI Application Factory and Error Handling | 4-6 | M1-02, M1-03 | `api/main.py`, `api/deps.py`, `api/errors.py`; tests | `create_app(...)` DI; lifecycle; request/correlation ID; standard error envelope; safe 500; router registration |
| M1-08 | Emergency and Input API Endpoints | 8-10 | M1-07, M1-05, M2 interfaces | `api/schemas.py`, `api/routes/emergency.py`; API tests | Text/audio intake, case retrieval, transcript edit, field update; validation; fake-service tests; errors; audit side effects |
| M1-09 | Resource and Recommendation API Endpoints | 4-6 | M1-08, M4 interfaces | `api/routes/resources.py`; API tests | Ambulance/hospital listing; recommendation/recompute; unavailable/ineligible resources never selectable; contract validation; error handling |
| M1-10 | Review, Audit and Evaluation API Endpoints | 6-8 | M1-05, M3 interfaces, evaluation artifacts convention | `api/routes/reviews.py`, `api/routes/audit.py`, `api/routes/evaluation.py`; tests | Approve/reject only from `pending_review`; duplicate/conflicting decisions rejected; audit query ordered; evaluation summary empty state or measured artifacts only |
| M1-11 | Backend, Storage and API Testing | 8-10 | M1-02 through M1-10 | Unit/API/integration/security tests; fixtures/fakes | Offline suite passes with temp SQLite and fakes; no real network calls; error envelope/security/state/audit tests cover requirements |
| M1-12 | Integration, Code Review and Team Coordination | 6-8 | All modules/interfaces available or faked | Integrated backend workflow; review notes; fixed contract/integration issues | Full backend workflow with fakes/temp DB passes; interface mismatches resolved with owners; no member work broken |
| M1-13 | Documentation, Viva and Release Preparation | 8-10 | M1-01 through M1-12 | Updated README/DB/API/architecture docs; viva notes; release-ready branch | Docs match implementation; viva questions answered; checks pass; `salman` reviewed and ready for confirmed merge into `main` |

## 4. Subtask Dependency Graph

```text
M1-01 (architecture/docs)
   |
   v
M1-02 (contracts) ---> M1-03 (settings)
   |
   +------------------> M1-04 (schema/db/seed) ---> M1-05 (repos/audit)
   |                                                |
   +------------------> M1-07 (app factory/errors) -+--> M1-08 (emergency API)
   |                                                        |
   |                         M2 interfaces -----------------+--> M1-09 (resources API)
   |                         M4 interfaces ------------------+        |
   |                                                                  v
   |                         M3 interfaces + M1-05 ----------> M1-10 (review/audit/eval API)
   |                                                                  |
   +------------------> M1-06 (data validation; needs fixtures)        v
                                                              M1-11 (tests)
                                                                      |
                                                                      v
                                                              M1-12 (integration)
                                                                      |
                                                                      v
                                                              M1-13 (docs/viva/release)
```

## 5. External Dependency Summary

| Partner | Contract / artifact Member 1 depends on | When needed |
|---|---|---|
| Member 2 | `PatientFields` semantics and unknown/null rules, `TranscriptResult`, extraction method behavior; synthetic text/audio fixtures | M1-02 (contracts), M1-06 (validation), M1-08 (integration) |
| Member 3 | `RecommendationDraft`, `SafetyResult`, orchestrator/tool protocols, audit event emission behavior; protocol fixtures/provenance | M1-02, M1-06, M1-10, M1-12 |
| Member 4 | `RouteResult`, ambulance/hospital recommendation models, resource services, graph/resource fixtures; evaluation artifact format | M1-02, M1-06, M1-09, M1-10, M1-12 |
| All | Ratification of `INTERFACE_AGREEMENT.md`; confirmation of proposed DDL/API decisions | M1-01/M1-02 before freezing contracts |

## 6. Milestone Targets and Commit Plan

The 30+ meaningful commits target by subtask is a planning baseline:

| Subtask | Target commits |
|---|---:|
| M1-01 | 2 |
| M1-02 | 3 |
| M1-03 | 2 |
| M1-04 | 3 |
| M1-05 | 3 |
| M1-06 | 2 |
| M1-07 | 2 |
| M1-08 | 3 |
| M1-09 | 2 |
| M1-10 | 2 |
| M1-11 | 2 |
| M1-12 | 2 |
| M1-13 | 2 |
| **Total** | **30** |

Commits must correspond to genuine verified milestones. The existing 59 commits on
`salman` are prior documentation work and are not counted toward the 30 new
Team Member 1 implementation commits.

## 7. M1-01 Architecture Status and Open Decisions

M1-01 reviewed and updated
[`03_SYSTEM_ARCHITECTURE.md`](03_SYSTEM_ARCHITECTURE.md) and
[`TEAM_MEMBER_1_INITIAL_ASSESSMENT.md`](TEAM_MEMBER_1_INITIAL_ASSESSMENT.md). The
architecture document now records decisions made in section 1.2 and nine open
cross-member/backend decisions (`OD-01` through `OD-09`) in section 12. They affect
later subtasks as follows:

| Open decision | Blocks before |
|---|---|
| OD-01 audio upload ownership and ASR failure semantics | M1-08 |
| OD-02 shared contract signature/naming drift | M1-02 |
| OD-03 age range mismatch | M1-02/M1-04 |
| OD-04 full settings surface and `.env.example` names | M1-03 |
| OD-05 one-review-per-case enforcement | M1-04/M1-05 |
| OD-06 evaluation summary artifact path/schema | M1-10 |
| OD-07 fixture formats and delivery schedule | M1-04/M1-06 |
| OD-08 supported local Python environment | M1-02 verification |
| OD-09 `schema_version` DDL convention | M1-04 |

These are recorded as pending confirmations rather than guessed behavior.

## 8. Completion Status at M1-13

| Subtasks | Status summary |
|---|---|
| M1-01..M1-05 | Implemented, documented and unit-tested offline (contracts, settings, schema/seed, repositories/audit) |
| M1-06 | Validator implemented/tested against temporary fixtures; real fixture run blocked until M2/M3/M4 deliveries |
| M1-07..M1-11 | Backend API, service layer, error envelope, review/audit/evaluation routes and offline API/security/integration tests implemented (178 tests passing) |
| M1-12 | Backend integration verified with `FakeOrchestrator` and temporary SQLite; real Member 2/3/4 integration blocked because those modules remain placeholders (documented in `18_INTEGRATION_GUIDE.md`) |
| M1-13 | Documentation, viva notes and release checklist prepared on `salman`; `salman`→`main` merge awaits explicit confirmation |

See [TEAM_MEMBER_1_RELEASE_CHECKLIST.md](TEAM_MEMBER_1_RELEASE_CHECKLIST.md) and
[TEAM_MEMBER_1_VIVA_AND_RELEASE.md](TEAM_MEMBER_1_VIVA_AND_RELEASE.md). M1-02
should not freeze contracts that depend on unresolved team decisions without an
explicit, documented assumption or confirmed resolution.
