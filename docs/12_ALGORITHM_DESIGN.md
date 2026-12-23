# 12 - Algorithm Design

## 0. Status

All algorithms below are **planned** for `src/triage/` unless stated. The Stage 1
`visual-mvp/` contains illustrative ETA logic and placeholders; it does not implement
A* or Dijkstra. Owner for routing/resource algorithms: Member 4. Owner for RAG
algorithms: Member 3.

## 1. Standard Documentation Template Used Below

Every algorithm section states: definition, purpose, why needed, input, output,
working principle, pseudocode, worked example, Python implementation plan, time and
space complexity, limitations, alternatives, and testing approach.

---

## 2. Graph Representation

- **Definition:** A graph `G = (V, E)` with nodes `V` and weighted edges `E`.
- **Purpose:** Model a synthetic road network.
- **Why needed:** Routing algorithms require an explicit data structure.
- **Input:** `road_nodes.csv`, `road_edges.csv`.
- **Output:** `Graph` with adjacency list `dict[str, list[Edge]]`.
- **Working principle:** Each edge stores `(target, weight_min, distance_km,
  street_name)`. Bidirectional edges are inserted in both directions. Weights must be
  positive (CHECK in validation).
- **Pseudocode:**

```text
Graph.add_edge(u, v, w):
    adjacency[u].append(Edge(v, w))
```

- **Example:** `mirpur_10 --(8 min)--> mirpur_1` and reverse if bidirectional.
- **Python plan:** `@dataclass(frozen=True) class Edge`; `class Graph` with
  `neighbors(node)`, `nodes()`, `has_node()`, `validate()`, `from_csv(paths)`.
- **Time:** construction O(V + E). **Space:** O(V + E).
- **Limitations:** no live updates, no turn restrictions, no time-dependent traffic.
- **Alternatives:** adjacency matrix O(V^2) memory (wasteful for sparse graphs).
- **Testing:** load fixture, validate connectivity, reject negative weights and
  self-loops, reject unknown endpoints.

---

## 3. Priority Queue with `heapq`

- **Definition:** A min-heap supporting insert and extract-min.
- **Purpose:** Efficiently extract the frontier node with smallest priority in A* and
  Dijkstra.
- **Why needed:** Avoids O(V) scan per extraction.
- **Input:** tuples `(priority, tie_breaker, node)`.
- **Output:** popped lowest-priority entry; stale entries are skipped via a
  best-known-cost map.
- **Working principle:** Python `heapq` is a binary min-heap array. Tuple comparison
  uses `priority`, then a monotonically increasing counter to avoid comparing nodes,
  then node id.
- **Pseudocode:**

```text
push(frontier, (priority, counter, node))
priority, _, node = heappop(frontier)
```

- **Python plan:** helper class `Frontier` wrapping `heapq` with `push`/`pop`, and
  duplicate-skip by comparing popped `g` with `best_g[node]`.
- **Time:** push/pop O(log n). **Space:** up to O(E) entries with lazy duplicates.
- **Limitations:** no decrease-key; duplicates increase memory but remain correct.
- **Alternatives:** `queue.PriorityQueue` (thread-safe overhead), indexed heap.
- **Testing:** order test, tie-breaking determinism, duplicate handling.

---

## 4. Dijkstra's Shortest Path (Baseline)

### 4.1 Definition and purpose

Dijkstra finds shortest paths from a source to all nodes (or one target) in a graph
with non-negative edge weights. It is the optimal baseline for our simulated travel
time and educational comparison target.

### 4.2 Input / output

- **Input:** `Graph`, `source`, `target`, optional edge weight function.
- **Output:** `RouteResult(found, path, cost_min, distance_km, explored_nodes,
  runtime_ms)`.

### 4.3 Working principle

Maintain tentative distance `dist[s]=0`; repeatedly extract the unvisited node with
smallest tentative distance; relax outgoing edges; stop when the target is popped
(early exit) or frontier is empty. Because weights are non-negative, the first time a
node is popped its distance is final.

### 4.4 Pseudocode

```text
function dijkstra(graph, source, target):
    dist = {source: 0}
    prev = {}
    frontier = MinHeap()
    frontier.push((0, counter++, source))
    explored = 0
    while frontier not empty:
        cost, _, u = frontier.pop()
        if cost > dist.get(u, INF): continue        # stale entry
        explored += 1
        if u == target: break
        for edge in graph.neighbors(u):
            v = edge.target
            new_cost = cost + edge.weight
            if new_cost < dist.get(v, INF):
                dist[v] = new_cost
                prev[v] = u
                frontier.push((new_cost, counter++, v))
    if target not in dist: return not found
    path = reconstruct(prev, source, target)
    return path, dist[target], explored
```

### 4.5 Worked example

Graph: `A-B=2, A-C=5, B-C=1, C-D=4, B-D=10`; source `A`, target `D`.

- Pop A (0): relax B=2, C=5.
- Pop B (2): relax C=3 (better than 5), D=12.
- Pop C (3): relax D=7 (better than 12).
- Pop D (7): stop. Path A-B-C-D, cost 7, explored 4.

### 4.6 Python plan

`src/triage/routing/dijkstra.py`; pure function; uses `Frontier`; reconstructs path
safely; returns explicit not-found result; no framework imports.

### 4.7 Complexity

- Time: O((V + E) log V) with a binary heap; O(E log V) typical bound with lazy
  duplicates. Early exit helps on average.
- Space: O(V + E) for dist/prev/heap.

### 4.8 Limitations

Explores uniformly in all directions; does not use goal knowledge; requires
non-negative weights; no live traffic.

### 4.9 Alternatives

Bellman-Ford (handles negative edges, slower), BFS (unweighted), Floyd-Warshall (all
pairs, O(V^3)).

### 4.10 Testing

Fixture graphs; path cost vs NetworkX
`nx.shortest_path_length(..., weight="travel_time_min")`; disconnected target;
source==target (cost 0, path [source]); multiple equal-cost paths handled
deterministically by tie-breaker; negative weight rejected.

---

## 5. A* Search

### 5.1 Definition

A* is a best-first shortest-path search that orders the frontier by

```text
f(n) = g(n) + h(n)
```

- `g(n)`: exact cost of the best known path from source to `n`.
- `h(n)`: heuristic estimate of cost from `n` to target.
- `f(n)`: estimated total path cost through `n`.

### 5.2 Purpose and why needed

A* is the primary routing algorithm and an educational contribution. With a good
heuristic it expands fewer nodes than Dijkstra while preserving optimality when the
heuristic is admissible (and, with graph-consistent heuristics and no reopening,
still optimal; we allow reopening or use consistent heuristic to be safe).

### 5.3 Input / output

- **Input:** `Graph`, `source`, `target`, heuristic function `h(node, target)`,
  weight attribute.
- **Output:** `RouteResult` with path, `cost_min`, `distance_km`, `explored_nodes`,
  `runtime_ms`, `found`.

### 5.4 Working principle

Maintain `g_score` (best known source->node cost), `came_from`, and heap entries
`(f, counter, g, node)`. When popping a node, skip stale entries (`g > g_score[node]`).
If target, reconstruct. Otherwise relax neighbors.

### 5.5 Pseudocode

```text
function astar(graph, source, target, h):
    g = {source: 0}
    came_from = {}
    frontier = MinHeap()
    frontier.push((h(source, target), counter++, 0, source))
    explored = 0
    while frontier not empty:
        f, _, cost_so_far, u = frontier.pop()
        if cost_so_far > g.get(u, INF): continue
        explored += 1
        if u == target: break
        for edge in graph.neighbors(u):
            v = edge.target
            new_g = cost_so_far + edge.weight
            if new_g < g.get(v, INF):
                g[v] = new_g
                came_from[v] = u
                frontier.push((new_g + h(v, target), counter++, new_g, v))
    if target not in g: return not found
    path = reconstruct(came_from, source, target)
    return path, g[target], explored
```

### 5.6 Heuristic design

For the synthetic road graph, use straight-line distance divided by a maximum
plausible speed, or an explicitly computed minimum-time-to-target lower bound.

Options:

1. **Haversine / Euclidean distance in meters** divided by `max_speed_mps` gives a
   time lower bound if coordinates and edge time are consistent (edge time >=
   straight-line distance / max_speed). Enforce `max_speed` >= fastest edge speed.
2. **Precomputed landmark lower bounds** (not needed initially).
3. **h = 0** reduces A* to Dijkstra (useful correctness test).

**Admissibility:** `h(n) <= true_cost(n, target)` for all `n`. With
`h = straight_line_distance / max_possible_speed`, and graph edge speeds never
exceeding `max_possible_speed`, this holds (assuming coordinates/metric consistency).
Verify in a test by checking `h(n) <= dist_to_target(n)` computed by Dijkstra for all
nodes on the fixture graph.

**Consistency (optional stronger property):** `h(n) <= w(n,m) + h(m)` for every edge
`n->m`. If consistent, each node is expanded once and A* optimal without reopening;
our implementation tolerates reopening by allowing better `g` updates.

### 5.7 Optimality conditions

A* returns an optimal path when:

- edge weights are non-negative,
- the heuristic is admissible (never overestimates), and
- the goal test occurs when a node is popped (not when generated), as in the
  pseudocode above.

If the heuristic overestimates (inadmissible), A* can return a suboptimal path
faster; that is a documented trade-off, not allowed in our routing comparisons.

### 5.8 Worked example (same graph as Dijkstra)

Graph above, coordinates approximate; suppose `h(A)=6, h(B)=4, h(C)=3, h(D)=0`
(admissible: true costs from B to D = 5 >= 4, from C to D = 4 >= 3).

- Push A f=6. Pop A, relax B g=2 f=6, C g=5 f=8.
- Pop B (f=6), relax C g=3 f=6 (improves 5), D g=12 f=12.
- Pop C (f=6), relax D g=7 f=7.
- Pop D (f=7), stop. Path A-B-C-D cost 7. Explored 4 nodes here; a stronger
  heuristic (e.g. h(A)=6,h(B)=4,h(C)=3) still explores C/D; with h(A)=4, h(B)=4,
  h(C)=3 path found with fewer expansions. Compare on real graph in benchmarks.

(Example is illustrative for the fixture; actual numbers come from tests.)

### 5.9 Python plan

`src/triage/routing/astar.py`, `heuristics.py` with
`make_h(heuristic_fn)`. Return `RouteResult` from `core`. Count one exploration per
non-stale pop (including target). Validate inputs (nodes exist, non-negative weights).

### 5.10 Complexity

- Time: depends on heuristic; worst case O((V + E) log V) like Dijkstra; with a
  perfect heuristic O(E) expansions in best cases.
- Space: O(V + E) for scores/maps/heap; explored count measured at runtime.

### 5.11 Limitations

- Optimality depends on admissible heuristic; coordinates must be consistent with
  weights.
- Not guaranteed to expand fewer nodes than Dijkstra on all instances.
- Static graph; no congestion or time windows.

### 5.12 Alternatives

Dijkstra (baseline), bidirectional A*, ALT landmarks, contraction hierarchies (not
needed for small synthetic graph), NetworkX `astar_path`/`shortest_path` for
verification only.

### 5.13 Testing

- For random (seeded) source/target pairs on fixture graph, `astar.cost ==
  dijkstra.cost == nx.shortest_path_length`.
- Admissibility test on all nodes against Dijkstra distances.
- `h=0` version matches Dijkstra cost.
- Inadmissible heuristic test documented to show suboptimality risk (expected
  finding, not used in production).
- Unreachable target returns `found=False`.
- Source == target returns cost 0.
- Exploratory reduction measured and reported only when actually run.
- Performance benchmark with `time.perf_counter`, repeated trials, report p50/p95.

---

## 6. Cosine Similarity

- **Definition:** Angle-based similarity between two vectors.
- **Purpose:** Rank protocol chunks against a query embedding.
- **Why:** Standard semantic similarity for dense embeddings.
- **Input:** two vectors (normalized embeddings). **Output:** scalar in [-1, 1].
- **Working principle:** dot product of unit vectors; FAISS `IndexFlatIP`.
- **Pseudocode:** `sim = dot(a,b) / (norm(a)*norm(b))`.
- **Example:** `a=[1,0]`, `b=[0.6,0.8]` -> 0.6.
- **Python plan:** exact brute-force reference in tests; FAISS search in runtime.
- **Time:** O(d) per pair; all pairs O(n*d). **Space:** O(d) per vector.
- **Limitations:** no lexical matching; depends on embedding model; score is not a
  calibrated probability.
- **Alternatives:** Euclidean/L2, BM25.
- **Testing:** hand-calculated cosine; normalized dot equality; zero-vector handling.

---

## 7. Top-K Retrieval

- **Definition:** Return the K highest-scoring items from a ranked candidate set.
- **Purpose:** Limit context passed to the agent and UI.
- **Input:** query vector, index, `K`.
- **Output:** ordered list of K chunk IDs with scores.
- **Working principle:** FAISS search returns K nearest ids; map to metadata; stable
  ordering by score then `chunk_id`.
- **Pseudocode:** `scores, ids = index.search(q, K); return [(chunk_ids[i], s)]`.
- **Example:** K=3 returns 3 best chunks; ties deterministic.
- **Python plan:** `Retriever.retrieve`; validate `1 <= K <= 10`.
- **Time:** O(n*d) for flat index search (small n). **Space:** O(K).
- **Limitations:** K choice affects precision/recall; small corpus; no diversity or
  MMR.
- **Alternatives:** threshold retrieval, MMR, reranking (future).
- **Testing:** known-vector ranking; K larger than ntotal handled; empty index.

---

## 8. Text Chunking

- **Definition:** Splitting documents into retrievable passages.
- **Purpose:** Fit embedding input limits and improve top-K precision; map citations.
- **Input:** markdown document; chunk budget/overlap settings.
- **Output:** ordered chunks with metadata and stable IDs.
- **Working principle:** heading-aware split, then sentence/paragraph accumulation up
  to budget with overlap; see [11_RAG_IMPLEMENTATION.md](11_RAG_IMPLEMENTATION.md).
- **Pseudocode:** accumulate units until max_chars; emit chunk; start next chunk with
  suffix overlap; strip whitespace; skip empties.
- **Example:** a 2000-char doc with 700/100 settings yields ~3 chunks.
- **Python plan:** `rag/chunker.py` pure functions.
- **Time:** O(n) over text length. **Space:** O(n).
- **Limitations:** may split semantic units; character budget approximates tokens.
- **Alternatives:** fixed token windows, semantic chunking (future).
- **Testing:** deterministic IDs; overlap correctness; no empty chunk; headings kept.

---

## 9. Embedding Generation

- **Definition:** Map text to dense fixed-dimensional vectors.
- **Purpose:** Enable semantic similarity search.
- **Input:** list of passages or single query.
- **Output:** float32 array `(n, d)` or `(d,)`, L2-normalized.
- **Working principle:** Sentence Transformer model encodes `"passage: "`/`"query:
  "` prefixed text; pooling produces sentence embedding; normalize.
- **Pseudocode:** `vecs = model.encode(prefixed, normalize_embeddings=True)`.
- **Example:** similar Bangla sentences have higher cosine than unrelated ones.
- **Python plan:** `rag/embedder.py`; batch size configurable; fake in tests.
- **Time:** model inference O(tokens^2) per text (transformer); batching amortizes.
- **Space:** O(n*d) vectors (768 dims for multilingual-e5-base).
- **Limitations:** model max length truncation; language/domain mismatch; not a
  calibrated representation.
- **Alternatives:** other multilingual encoders, BM25.
- **Testing:** fake deterministic embeddings; real-model smoke test optional slow;
  normalization check; dimension check.

---

## 10. Ambulance Availability Filtering and Route Selection

- **Definition:** Deterministic filter-first selection of a simulated ambulance.
- **Purpose:** Never recommend an unavailable ambulance; pick the lowest simulated
  route cost among eligible units.
- **Input:** ambulance table, origin node, graph.
- **Output:** selected ambulance + route (A*), excluded list with reasons.
- **Working principle:**
  1. Filter `status == "available"` (plus optional constraints: fuel > threshold,
     crew > 0 if configured).
  2. For each candidate, compute A* route from ambulance node to case location node.
  3. Discard unreachable with reason `no_route`.
  4. Rank by `(cost_min, ambulance_id)`; choose first.
  5. Also compute Dijkstra route for comparison/reporting.
- **Pseudocode:**

```text
eligible = [a for a in ambulances if a.status == "available" and a.crew_count > 0]
for a in eligible:
    r = astar(graph, a.node_id, origin)
    if not r.found: exclude(a, "no_route")
    else: candidates.append((r.cost_min, a, r))
sort candidates by (cost, id)
selected = candidates[0] if candidates else None
```

- **Example:** A1 available 4 min away, A2 busy (excluded `status_busy`), A3
  available no route (excluded `no_route`) -> select A1.
- **Python plan:** `resources/ambulance_service.py`; pure function; no DB imports.
- **Time:** O(A * (E log V)) for A candidates. **Space:** O(A * V) worst case for
  paths/results; small A.
- **Limitations:** static statuses; no dispatch reservation; no multi-ambulance
  assignment. This is greedy filtering/ranking, **not** a full optimization or CSP
  solver.
- **Alternatives:** min-cost assignment/ILP for multiple casualties (out of scope).
- **Testing:** unavailable never selected; unreachable excluded with reason; empty
  candidate list yields no recommendation and review; deterministic tie-break;
  Dijkstra/A* cost equality.

---

## 11. Hospital Eligibility Filtering and Ranking

- **Definition:** Deterministic rule-based filtering followed by ranking by simulated
  route cost. **Not** a full constraint satisfaction problem (CSP) solver; do not
  describe or claim a CSP solver.
- **Purpose:** Recommend only hospitals that satisfy explicit simulated constraints.
- **Input:** hospital rows + facilities, origin node, graph, optional required
  facility set derived from documented rules (not from the LLM).
- **Output:** ranked eligible hospitals with estimated route cost, reason strings,
  and excluded hospitals with reasons.
- **Working principle:**
  1. Exclude if `status != "open"` (`reason="not_open"`).
  2. Exclude if `ed_active != 1` (`reason="ed_inactive"`).
  3. Exclude if `ed_beds_free <= 0` (`reason="no_capacity"`).
  4. Exclude if any required facility is unavailable (`reason="missing_facility:<name>"`).
  5. Compute A* route from origin to hospital node; exclude if no path
     (`reason="unreachable"`).
  6. Rank remaining by `(estimated_cost_min, hospital_id)`.
- **Pseudocode:**

```text
eligible = []
for h in hospitals:
    reason = None
    if h.status != "open": reason = "not_open"
    elif not h.ed_active: reason = "ed_inactive"
    elif h.ed_beds_free <= 0: reason = "no_capacity"
    elif not required.issubset(h.available_facilities): reason = "missing_facility"
    else:
        r = astar(graph, origin, h.node_id)
        if not r.found: reason = "unreachable"
    if reason: excluded.append((h.id, reason))
    else: eligible.append((r.cost_min, h, r))
sort eligible by (cost, id)
```

- **Example:** H1 open, ED active, 3 beds, has required facilities, route 9 min ->
  rank 1; H2 open but no beds -> excluded `no_capacity`; H3 diversion -> excluded
  `not_open`.
- **Python plan:** `resources/hospital_service.py`; required facility rules live in
  deterministic code/config and must be documented; never parsed from LLM text.
- **Time:** O(H * (E log V)). **Space:** O(H * V) worst case; small H.
- **Limitations:** rules are simple and synthetic; required-facility mapping is a
  design choice requiring supervisor review; no real hospital data; not a CSP
  solver.
- **Alternatives:** CSP/optimization for complex constraints (not implemented),
  multi-objective ranking (future).
- **Testing:** one case per exclusion reason; all-excluded yields none + reasons;
  ranking order; route cost matches A*; required facilities case; tie-break.

---

## 12. Evaluation Metrics (Algorithms)

- **Definition:** Quantitative measures of module performance.
- **Purpose:** Enable reproducible comparisons.
- **Metrics and formulas:**
  - WER: `(S+D+I)/N`.
  - Precision: `TP/(TP+FP)`; Recall: `TP/(TP+FN)`; F1: `2PR/(P+R)`.
  - Precision@K: relevant in top K / K; Recall@K: relevant in top K / total relevant.
  - Routing: route cost, explored nodes, runtime; p50/p95 via sorted percentiles
    (define interpolation method, e.g. NumPy default linear).
  - Tool-call accuracy: valid expected tool calls / total expected, with invalid-call
    rate separately.
  - Safety failure: count of invariant violations per defined check list.
- **Pseudocode:** per-metric functions with explicit empty-denominator behaviour.
- **Python plan:** `src/triage/evaluation/`; hand-calculated unit tests.
- **Complexity:** O(n) per metric mostly.
- **Limitations:** small synthetic samples; not clinical validity; latency hardware
  dependent.
- **Alternatives:** bootstrap confidence intervals (optional future).
- **Testing:** exact fixtures; zero-division behaviour; deterministic reruns.

## 13. Complexity Summary

| Algorithm | Time | Space |
|---|---|---|
| Graph build | O(V+E) | O(V+E) |
| Heap push/pop | O(log n) | O(n) |
| Dijkstra | O((V+E) log V) | O(V+E) |
| A* | worst O((V+E) log V); heuristic-dependent | O(V+E) |
| Cosine (pair) | O(d) | O(d) |
| Flat top-K search | O(n*d) | O(K) |
| Chunking | O(n) | O(n) |
| Embedding (transformer) | model-dependent | O(n*d) |
| Ambulance filtering | O(A(E log V)) | O(AV) |
| Hospital filtering | O(H(E log V)) | O(HV) |

## 14. What We Must Not Claim

- That A* is always faster than Dijkstra; only report measured explored nodes/time.
- That hospital filtering is a CSP solver; it is rule-based filtering + ranking.
- That heuristics are admissible without a test showing `h(n) <= true cost`.
- That synthetic route costs reflect real travel time or traffic.
