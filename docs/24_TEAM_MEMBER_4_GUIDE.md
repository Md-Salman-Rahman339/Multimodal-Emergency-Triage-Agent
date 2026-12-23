# 24 - Team Member 4 Guide

## Role: Algorithms, Resource Optimization, Frontend and Evaluation Integration

**Name:** [Full Name]  
**Estimated effort:** 96-118 person-hours  
**Primary ownership:** `src/triage/routing/`, `src/triage/resources/`,
`app/` (full dashboard), `src/triage/evaluation/` runner and report, `data/graph/`,
`docs/12_ALGORITHM_DESIGN.md`, `docs/16_FRONTEND_DESIGN.md`,
`docs/17_TESTING_AND_EVALUATION.md`.

## 1. Responsibilities

1. Design synthetic road graph and resource datasets (ambulances, hospitals,
   facilities, nodes, edges).
2. Implement graph model, admissible heuristic, custom A*, Dijkstra baseline; compare
   cost/explored nodes/runtime; complexity analysis; NetworkX verification.
3. Implement ambulance filtering + route selection and hospital eligibility +
   ranking with explicit exclusion reasons (rule-based, not CSP).
4. Expose routing/resource tools compatible with M3's tool schemas.
5. Build the six-page full Streamlit dashboard calling the API; implement review
   controls, maps, charts, empty/error states.
6. Build evaluation runner and aggregation; integrate metrics from M2/M3/M1; produce
   measured artifacts and dashboard summary.
7. Write algorithm, resource, UI and end-to-end tests; lead evaluation analysis.

## 2. Learning Prerequisites (in order)

1. Python data structures, `heapq`, `time` - https://docs.python.org/3/tutorial/
2. Graph theory: nodes/edges, weighted graphs, adjacency list, BFS/DFS basics.
3. A* introduction (interactive) -
   https://www.redblobgames.com/pathfinding/a-star/introduction.html
4. Dijkstra and priority queues; Big-O for graph algorithms.
5. NetworkX shortest paths for verification -
   https://networkx.org/documentation/stable/
6. Pandas CSV loading/validation - https://pandas.pydata.org/docs/
7. Streamlit (forms, session state, navigation, caching, uploads) -
   https://docs.streamlit.io/
8. Plotly Python charts - https://plotly.com/python/
9. HTTPX client basics.
10. pytest; metrics/percentiles with NumPy.

Implement and test graph algorithms before UI; write metric functions before charts.

## 3. Technologies You Own

Python, `heapq`, NetworkX (tests/verification only), Pandas, NumPy, HTTPX, Streamlit,
Plotly, Folium or PyDeck (synthetic map), pytest.

## 4. Expected Files

```text
src/triage/routing/
    __init__.py
    graph.py
    heuristics.py
    astar.py
    dijkstra.py
src/triage/resources/
    __init__.py
    ambulance_service.py
    hospital_service.py
data/graph/
    nodes.csv
    edges.csv
    ambulances.csv
    hospitals.csv
    hospital_facilities.csv
    location_aliases.json
app/
    app.py
    pages/1_Emergency_Control_Center.py
    pages/2_Emergency_Input.py
    pages/3_Patient_Extraction.py
    pages/4_Ambulance_Routing.py
    pages/5_Hospital_Recommendation.py
    pages/6_Evaluation_Dashboard.py
    components/banner.py, cards.py, tables.py, map_view.py, review_controls.py
    utils/clients.py, session.py, formatting.py
src/triage/evaluation/
    runner.py
    routing_metrics.py
    system_metrics.py
    report.py
scripts/run_evaluation.py
tests/unit/test_graph.py
tests/unit/test_astar.py
tests/unit/test_dijkstra.py
tests/unit/test_recommendations.py
tests/integration/test_workflow.py
tests/evaluation/test_routing_metrics.py
docs/12_ALGORITHM_DESIGN.md
docs/16_FRONTEND_DESIGN.md
docs/17_TESTING_AND_EVALUATION.md
```

## 5. Input/Output Contracts

- **Input:** graph CSVs, resource CSVs, origin/destination node IDs,
  `required_facilities`, `PatientFields` (location node), API base URL (UI).
- **Output routing:** `RouteResult(found, path_node_ids, cost_min, distance_km,
  explored_nodes, runtime_ms)`.
- **Output resources:** `AmbulanceRecommendation`, `HospitalRecommendation` with
  selected/ranked and excluded resources with reasons.
- **Output UI:** API requests via `TriageAPI` protocol; no direct DB/model imports.
- **Dependencies:** `core` types (M1), tool schemas (M3), API endpoints (M1).

## 6. Implementation Steps

### Step 1 - Synthetic graph and resources

1. Create 30-60 named nodes (areas/intersections) with synthetic coordinates; 50-120
   edges with positive `travel_time_min` consistent with distance and urban speed;
   ensure connectivity; include landmark aliases used by scenarios.
2. Create 5-10 ambulances covering all statuses; 3-5 hospitals with at least one case
   per exclusion reason; facility table.
3. Validate with script/tests: unique IDs, FK-like references, positive weights,
   connected graph; document all values are synthetic.

### Step 2 - Graph and algorithms

1. `graph.py`: `Edge` dataclass, `Graph` with adjacency list, `from_csv`, `validate`,
   neighbor iteration; reject negative/zero/self-loop edges.
2. `heuristics.py`: straight-line distance / max speed lower bound; document
   assumptions; test admissibility against Dijkstra distances on fixture graph.
3. `dijkstra.py` and `astar.py`: `heapq` with counter tie-break, stale-entry skip,
   path reconstruction, explored count, `time.perf_counter` runtime, explicit
   not-found. A* accepts heuristic function; `h=0` matches Dijkstra.
4. Tests vs NetworkX and each other on seeded pairs; complexity notes.

### Step 3 - Resource services

1. `ambulance_service.py`: filter `status=="available"` (+ crew>0 rule), route each
   candidate from ambulance node to origin, exclude unreachable with reasons, pick
   min `(cost, id)`, compute A* and Dijkstra for comparison.
2. `hospital_service.py`: filter open/ED active/capacity>0/required facilities;
   route; exclude unreachable; rank eligible by `(cost, id)`; emit reasons for every
   excluded; all-excluded returns none.
3. Required-facility rules are deterministic constants/config documented and
   approved; never parsed from LLM output.
4. Tests for invariants: unavailable/unreachable/incapable never recommended; reasons
   present; deterministic tie-break; no CSP claims.

### Step 4 - Frontend

1. Implement `utils/clients.py` (HTTPX + typed `APIError`) and `session.py` helpers.
2. `app.py`: page config, navigation, persistent disclaimer banner.
3. Build pages per [16_FRONTEND_DESIGN.md](16_FRONTEND_DESIGN.md): inputs, cases,
   extraction form, routing comparison + map, hospital ranking + approve/reject,
   evaluation dashboard with measured-only data and empty state.
4. Ensure loading/empty/error states; no hardcoded metrics; no domain logic in UI.
5. Test with fake client; manual checklist when API available.

### Step 5 - Evaluation runner

1. `scripts/run_evaluation.py` + `runner.py`: load frozen split, run pipeline with
   configured adapters (real or fake), collect predictions, call metric modules from
   M2/M3/your routing metrics, write `experiments/<run_id>/` artifacts and summary.
2. `routing_metrics.py`: cost/explored/runtime comparison; `system_metrics.py`: p50/p95
   latency, failure rate; `report.py`: JSON/Markdown summary with config/commit/split
   hash.
3. Define five experiments (see [17_TESTING_AND_EVALUATION.md](17_TESTING_AND_EVALUATION.md));
   run only after modules exist; report measured results with n/config.
4. Dashboard consumes summary via `GET /api/evaluation/summary`; if absent show empty.

## 7. Testing Responsibilities

- Graph validation, heuristic admissibility, A*/Dijkstra optimality vs NetworkX,
  no-path/source==target/tie-break, explored/runtime recorded.
- Resource invariant tests covering every exclusion reason and all-excluded.
- Evaluation metric hand-calculated tests; deterministic reruns.
- UI helper tests/fake-client state tests; manual QA checklist.
- Integration/e2e workflow test with fakes (co-owned with M1).
- `ruff`, `ruff format --check`, `mypy`, `pytest`.

## 8. Documentation Responsibilities

- `12_ALGORITHM_DESIGN.md`: keep asymptotic analysis and assumptions accurate.
- `16_FRONTEND_DESIGN.md`: page/data/state mappings; note visual-mvp vs app.
- `17_TESTING_AND_EVALUATION.md`: metric definitions, experiments, measured results
  only after runs; empty table until then.
- README dashboard description, run commands, demo script.
- Update `project-status.md` only for verified features.

## 9. Integration Responsibilities

- Provide graph/resource services matching M3 tool schemas; share location alias map
  with M2.
- Provide fakes (`FakeGraph`, resource services) for integration tests.
- Coordinate API response shapes with M1 for all six pages.
- Supply routing/resource/system metrics to evaluation runner; ensure dashboard
  shows only measured artifacts.
- Lead final demo dry-run.

## 10. Task List (Personal)

| ID | Task | Est. hrs | Depends |
|---|---|---:|---|
| M4-01 | Graph + resource CSVs + validation | 12-16 | contracts |
| M4-02 | Graph model + tests | 6-8 | M4-01 |
| M4-03 | Dijkstra + tests | 4-6 | M4-02 |
| M4-04 | Heuristic + A* + tests | 8-10 | M4-02/03 |
| M4-05 | Ambulance service + tests | 6-8 | M4-04 |
| M4-06 | Hospital service + tests | 8-10 | M4-04 |
| M4-07 | API client + app shell/banner | 4-6 | M1 API |
| M4-08 | Six dashboard pages | 16-20 | M4-07, API |
| M4-09 | UI states + manual QA | 4-6 | M4-08 |
| M4-10 | Evaluation runner + metrics | 12-16 | M2/M3 metrics |
| M4-11 | Five experiments + report | 10-12 | M4-10, all |
| M4-12 | Integration/e2e tests | 6-8 | M1/M3 |
| M4-13 | Docs, demo, viva | 8-10 | all |

## 11. Presentation and Viva

Explain graph representation, priority queue, Dijkstra, A* `f=g+h`, admissible
heuristics and optimality, complexity, filtering/ranking (not CSP), why A* is not
always faster, dashboard state handling, and evaluation methodology/latency
percentiles. Be ready to derive complexity and draw a small A* trace.

## 12. Definition of Done

- Graph/resource fixtures validated; A*/Dijkstra optimality tests pass; resource
  invariants tested.
- Six-page full dashboard works against API with all states; no fake metrics.
- Evaluation runner produces reproducible artifacts; all reported numbers trace to
  artifacts.
- Integration workflow works with fakes and seeded synthetic data.
- Docs, README, status and demo script are accurate.
