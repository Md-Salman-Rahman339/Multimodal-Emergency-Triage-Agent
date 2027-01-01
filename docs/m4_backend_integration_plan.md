# Backend, Database and Runtime Integration Plan

Date: 2027-01-01. Scope: complete the backend/database integration for the
Multimodal Emergency Triage Agent using the existing synthetic fixtures and
implemented Member 2/3 modules. Audio transcription remains deferred as agreed;
the text pipeline is the integration target. Academic simulation only; no real
emergency use, no real patient data, and no fabricated measurements.

## 1. Inspection Findings

### 1.1 What is already implemented

- Shared contracts and enums in `src/triage/core/`.
- Settings with secret-safe `SecretStr` fields in `src/triage/config/settings.py`.
- SQLite schema, connection/transaction helpers, repositories and audit storage in
  `src/triage/storage/`.
- FastAPI routes, DI, error envelopes and application service in `src/triage/api/`.
- Member 2: Bangla/Banglish normalization, regex/hybrid extraction, LLM adapter,
  audio preprocessing and faster-whisper adapter in `src/triage/nlp/`,
  `src/triage/llm/`, `src/triage/speech/`.
- Member 3: chunker, embedders, FAISS store/retriever, tool registry,
  orchestrator, safety rules, escalation and guarded audit/review helpers in
  `src/triage/rag/`, `src/triage/agent/`, `src/triage/safety/`.
- Member 4 frontend in `app/` calling the API only.
- Synthetic fixtures in `data/graph/` (36 nodes, 68 edges, 8 ambulances,
  5 hospitals, facility matrix, location aliases), `data/protocols/` (6 draft
  protocol documents), `data/scenarios/`, and `data/audio/`.

### 1.2 Missing or broken backend/database pieces

1. `src/triage/routing/__init__.py` and `src/triage/resources/__init__.py` are
   placeholders: no graph model, A*, Dijkstra, heuristic, comparator, ambulance
   service, or hospital service exists.
2. `src/triage/api/main.py` default app injects `_UnavailableOrchestrator`, so
   every text/audio submission and recompute returns `503`.
3. No composition root builds the real orchestrator with the regex/hybrid
   extractor, protocol retriever, deterministic routing/resources, safety
   validator and SQLite repositories.
4. The orchestrator persists only the `recommendations` row; recommendation
   sources, hospital rankings and route rows are never persisted by the API
   service, so `GET /api/emergency/{case_id}` has empty sources/hospital
   entries/routes even after a real pipeline run.
5. Protocol chunks are not imported into SQLite, so persisting citations would
   fail the `recommendation_sources.chunk_id` foreign key unless chunks are
   seeded/indexed first.
6. Default `create_app` uses raw SQLite review/audit repositories; it does not
   automatically enforce Member 3's human-only review guard and redacted audit
   wrapper (`GuardedReviewRepository` / `GuardedAuditRepository`).
7. Seeding logic lives only in `scripts/seed_db.py`; the backend runtime cannot
   idempotently ensure synthetic fixtures are present on startup.
8. No local RAG index is built by default. `HashFakeEmbedder` exists for
   deterministic offline use; the real E5 model is optional and requires
   `sentence-transformers` and model weights.
9. No measured evaluation artifact exists for the evaluation dashboard; the
   Member 2 extraction evaluator produces a report but does not write the
   `experiments/<run>/metrics.json` artifact consumed by
   `GET /api/evaluation/summary`.
10. Audio/ASR integration remains explicitly deferred; the default runtime will
    not claim ASR success without an adapter and will keep audio failures safe
    and audited.

## 2. Implementation Architecture

### 2.1 Routing (`src/triage/routing/`)

- `graph.py`: immutable `Edge`/`Node`/`Graph`, CSV and SQLite loaders, validation
  (positive weights, non-empty IDs, known endpoints, no self-loops, duplicate
  edge rejection), deterministic sorted neighbor iteration.
- `heuristics.py`: haversine straight-line distance divided by the fixture
  maximum speed (40 km/h), converted to minutes; admissible/consistent against
  the synthetic edge weights; explicit conservative fallback when coordinates
  are missing.
- `dijkstra.py`: uniform-cost best-first search with `heapq`, lazy duplicate
  skipping, deterministic `(cost, counter, node)` ordering, early exit, path
  reconstruction, explored-node count and runtime measurement.
- `astar.py`: A* using `f(n) = g(n) + h(n)` with admissible heuristic, same
  deterministic tie-breaking and path reconstruction; explicit not-found result.
- `comparator.py`: `AStarDijkstraComparator` implementing the agent
  `RouteComparatorProtocol`, returning `ComparisonRouteOutput` with both
  `RouteResult` values.

### 2.2 Resources (`src/triage/resources/`)

- `ambulance_service.py`: filters available ambulances with crew > 0, routes each
  from its home node to the patient origin, excludes unavailable/crewless/
  unreachable units with explicit reasons, selects the deterministic minimum
  `(cost_min, ambulance_id)`, and computes both A* and Dijkstra for the selected
  unit.
- `hospital_service.py`: applies deterministic eligibility rules (open status,
  active ED, capacity > 0 and free beds > 0, required facilities, reachable
  route), ranks eligible hospitals by `(estimated_cost_min, hospital_id)`, and
  emits exclusion rows with explicit reasons for every ineligible hospital.
  Required facilities come only from `derive_required_facilities`.

### 2.3 Protocol index initialization (`src/triage/rag/`)

- Build deterministic chunks from `data/protocols` using the configured
  `include_drafts` policy, embed with the configured backend
  (`hash` deterministic offline default, `e5` when explicitly configured), build
  an in-memory `FAISSStore`, and upsert protocol documents/chunks into SQLite so
  citations have valid foreign keys.

### 2.4 Storage seeding refactor (`src/triage/storage/seed.py`)

- Move the existing synthetic fixture parsing/upsert logic from
  `scripts/seed_db.py` into an importable storage module.
- Keep `scripts/seed_db.py` as a thin CLI wrapper so existing tests and commands
  continue to work.
- Add `ensure_seeded_database` used by the default runtime startup when
  `AUTO_SEED_DATA=true`.

### 2.5 Composition root (`src/triage/bootstrap.py`)

- `BackendRuntime` builds repositories, loads/seeds synthetic fixtures, loads the
  graph from SQLite (fallback to CSV), builds the extractor (regex by default;
  hybrid when a real LLM provider/key/model is configured and valid), builds the
  protocol retriever, constructs ambulance/hospital/comparator services, and
  creates `TriageOrchestrator` with catalogs, graph node IDs and location
  aliases.
- `create_default_app(settings)` wires the real runtime lazily/at startup,
  guarded audit/review wrappers, report health `index_loaded`, and keeps import
  side effects minimal.

### 2.6 Persistence and guard fixes (`src/triage/api/`)

- `EmergencyService` persists recommendation sources, hospital ranking/exclusion
  rows and A*/Dijkstra route rows after pipeline/compute outcomes using the
  existing `SQLiteRecommendationRepository` and `SQLiteRouteRepository`.
- `create_app` ensures raw audit/review repositories are wrapped by
  `GuardedAuditRepository` and `GuardedReviewRepository` unless already guarded,
  enforcing redaction and human-only approval in the default API.
- Existing injected-fake tests remain compatible because wrapped repositories do
  not change valid `op-*` reviewer flows and fake orchestrator results produce
  no unsupported artifacts.

### 2.7 Evaluation artifact

- Add a reproducible offline evaluation runner that uses the synthetic dev
  scenarios, protocol retrieval labels/queries and routing comparison to write
  `experiments/<run_id>/metrics.json` in the shape consumed by
  `GET /api/evaluation/summary` and the frontend Evaluation Dashboard.
- No numbers are fabricated; all values are computed from synthetic data.

## 3. Environment Settings Added

| Variable | Default | Purpose |
|---|---|---|
| `DATA_DIR` | `./data` | Synthetic graph/protocol/scenario root used by runtime startup and evaluation. |
| `EMBEDDING_BACKEND` | `hash` | `hash` = deterministic offline fake embedder; `e5` = sentence-transformers E5 model. |
| `PROTOCOL_INCLUDE_DRAFTS` | `true` | Include clearly-labelled draft protocols for local simulation; set false for approved-only. |
| `AUTO_SEED_DATA` | `true` | Idempotently seed synthetic fixtures on startup when the database has no resources. |

Existing `LLM_*` settings are used for optional hybrid extraction when configured;
missing/placeholder values keep deterministic regex extraction working without an
API key.

## 4. Verification Plan

1. Unit tests for graph loaders/validation, Dijkstra, A*, heuristic admissibility,
   comparator, ambulance service exclusions/selection, hospital
   eligibility/ranking/exclusions, seed refactor, settings and RAG initializer.
2. API/storage tests for guarded audit/review wiring and recommendation artifact
   persistence.
3. Integration tests with real `create_default_app`/runtime on a temporary SQLite
   database:
   - text intake -> extraction -> retrieval -> routing/resources -> safety ->
     pending review with persisted citations/hospital entries/routes;
   - operator field correction -> recompute -> persisted updated recommendation;
   - human approve/reject -> terminal state, audit ordering, duplicate conflict;
   - keyword/unknown preservation and injection-safety sanity;
   - evaluation summary artifact generation and serving;
   - audio remains safe/deferred and never claims ASR success without an adapter.
4. Quality gates: `pytest`, `ruff check .`, `ruff format` for changed code,
   `mypy`.
5. Documentation update covering architecture, settings, startup, seeded data,
   limitations, and manual smoke commands.

## 5. Commit Plan (20 meaningful commits)

1. Backend/database inspection and plan.
2. Seed logic refactor into `triage.storage.seed`.
3. Runtime settings for data directory, embedding backend, drafts and auto-seed.
4. Graph model and CSV/SQLite loaders with tests.
5. Dijkstra baseline with tests.
6. Admissible heuristic and A* with tests.
7. A*/Dijkstra comparator for the agent tool.
8. Ambulance selection service with exclusion reasons and tests.
9. Hospital eligibility/ranking service with exclusion reasons and tests.
10. Protocol index initializer (SQLite chunks + FAISS store) with tests.
11. Persist recommendation sources, hospital entries and routes in API service.
12. Wire guarded audit and human-only review wrappers into API app.
13. Composition runtime builder with tests.
14. Replace placeholder default application with real runtime startup wiring.
15. Full real-runtime text/API integration tests.
16. Offline system evaluation runner and measured artifact generation.
17. Frontend/API compatibility adjustments driven by real runtime responses.
18. Database/runtime quality fixes from end-to-end verification.
19. Backend API/database documentation updates.
20. Final runtime documentation, .env example and verification record.

## 6. Final Verification Record

Verified on 2027-01-01 with the repository `.venv`:

- `PYTHONPATH=src pytest -q`: **603 passed**, 1 third-party Starlette/httpx warning.
- `ruff check .`: **All checks passed**.
- `mypy`: **Success: no issues found in 69 source files**.
- `ruff format --check src/triage tests scripts`: **139 files formatted**
  (the repository-wide check retains the unrelated pre-existing
  `docs/member_2_task_left.md` baseline formatting issue).
- Real default application (`triage.bootstrap.build_default_application`) on a
  temporary SQLite DB: startup seeds 36 nodes / 68 CSV edges (135 directed edges) /
  8 ambulances / 5 hospitals / 6 draft protocol documents, builds the protocol
  index with chunk persistence, processes Bangla text to `pending_review`, stores
  citations/hospital entries/routes, supports operator corrections/recompute and
  human-only approve/reject, and rejects automated reviewers with `409`.
- Deferred audio path verified: audio uploads create pending-review cases with
  `asr_failed`, explicit missing fields and `transcript: null` (never a fabricated
  transcript).
- Offline system evaluation (`scripts/run_evaluation.py --system`) writes
  `experiments/<run_id>/metrics.json` and is served by
  `GET /api/evaluation/summary`; the frontend evaluation parser renders measured
  extraction/retrieval/routing/latency/safety groups while WER/tool-call groups
  remain "Not yet measured".
