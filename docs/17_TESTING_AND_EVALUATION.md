# 17 - Testing and Evaluation Plan

## 1. Status

This document defines tests and metrics to implement. **No full-system test results
or evaluation metrics have been measured.** The Stage 1 `visual-mvp/` Evaluation
Dashboard contains illustrative demo values, which are not measurements and must not
be cited as results. Current offline tests are `tests/unit/test_import.py`,
`tests/unit/test_contracts.py` (shared contract validation/serialization, 61 tests)
and `tests/unit/test_settings.py` (settings loading/validation/secret masking, 40
tests), `tests/unit/test_storage.py` (schema constraints, DB helpers, transaction
rollback and seed script, 11 tests), `tests/unit/test_audit.py` (ordered append-only
audit storage and concurrent appends, 9 tests) and `tests/unit/test_repository.py`
(case/resource/route/recommendation/protocol repositories, review transaction and
concurrent decisions, 14 tests) and `tests/unit/test_validate_data.py` (graph,
resource, scenario/gold, split leakage, protocol provenance and PII validation, 9
tests). API and security tests in `tests/api/` cover 29 tests with FastAPI
`TestClient`, fakes and temporary SQLite; `tests/integration/test_workflow.py` adds
4 end-to-end workflow tests with the fake orchestrator. Total offline suite: **178
tests passing**. Streamlit/E2E browser tests and measured evaluation experiments
remain planned; no metric has been measured.

## 2. Testing Pyramid

```mermaid
flowchart TB
    E2E[End-to-end workflow tests: few, fake adapters]
    INT[Integration/API tests: modules + temp DB]
    UNIT[Unit tests: many, pure functions, fakes]
    UNIT --> INT --> E2E
```

| Level | Location | Scope | External services |
|---|---|---|---|
| Unit | `tests/unit/` | Contracts, normalization, extractors, chunker, metrics, A*/Dijkstra, filters, safety rules | None (fakes) |
| API | `tests/api/` | FastAPI routes, validation, error envelope, state transitions | Fake adapters + temp SQLite |
| Integration | `tests/integration/` | Orchestrator + tools + repos | Fakes + temp DB |
| E2E | `tests/e2e/` | Streamlit/API or API workflow text/audio -> approve/reject -> audit | Fakes; optional real model marked slow |
| Evaluation | `tests/evaluation/` | Metric functions with hand-calculated fixtures | None |
| Algorithm | `tests/unit/test_astar.py`, `test_dijkstra.py`, `test_recommendations.py` | Optimality vs Dijkstra/NetworkX, filters | None |
| Optional slow | marked `@pytest.mark.slow` | Real faster-whisper, real embedding model, real LLM | Local model / API credentials not required for CI |

Commands:

```powershell
pytest                       # offline default suite
pytest -m "not slow"         # explicit
pytest tests/unit/test_astar.py
ruff check .
ruff format --check .
mypy
```

## 3. Metric Definitions

Let:
- `S` substitutions, `D` deletions, `I` insertions, `N` reference words -> WER.
- `TP`, `FP`, `FN` per field/symptom class -> Precision `TP/(TP+FP)`, Recall
  `TP/(TP+FN)`, F1 `2PR/(P+R)`; zero denominators -> 0 with explicit handling.
- Retrieval: relevance labels defined by a documented rubric and reviewed.

### 3.1 ASR

- **WER** = `(S + D + I) / N` after documented normalization (same for ref/hyp).
- Report per clip, mean, median, and split by clean/noisy condition. Include model
  size, compute type, device, audio count, and runtime.
- Optional: Character Error Rate if normalized text differs in spacing; document
  whether it is used.

### 3.2 NLP extraction

- Per-field and macro/micro symptom Precision, Recall, F1.
- Exact-set match for symptoms.
- Location text match (after normalization) and node-link accuracy.
- Age exact accuracy; null-when-absent rate.
- Consciousness/breathing per-class metrics and unknown handling.
- Missing-field exact match.
- **Fabricated-value rate:** fields predicted non-null where gold is null/unknown
  divided by gold-null opportunities (important safety metric).
- Compare regex baseline vs LLM vs hybrid on dev, then one frozen test run.

### 3.3 RAG

- **Precision@K** = relevant retrieved in top K / K.
- **Recall@K** = relevant retrieved in top K / total relevant (where labels exist).
- **MRR** optional.
- Source attribution correctness: cited chunks exist and are relevant.
- No-result behaviour: queries without coverage should not be silently scored as
  correct.
- Report K values, model, chunking parameters, corpus checksum, label rubric,
  reviewer agreement.

### 3.4 Routing

- **Route cost (min)** for A* and Dijkstra; assert equality on admissible heuristic.
- **Explored nodes** for both (mean, median, per-case).
- **Runtime** per algorithm (p50/p95) on recorded hardware.
- Distance/path length optional.
- Report graph size (V, E), heuristic definition, and number of query pairs.
- NetworkX verification result: count of mismatches (expected 0; report if not).

### 3.5 Agent and safety

- **Tool-call accuracy:** correct expected tool calls / total expected.
- **Invalid tool-call rate:** rejected calls / attempted calls.
- **Tool failure handling:** injected failure cases that end in review (not
  approval) / total injected cases.
- **Safety rule violations:** violations per defined SR rule; total violations /
  total checks; identify rule IDs and case IDs.
- **Audit completeness:** cases with all required ordered events / total cases.
- **Human review gate:** attempts to reach `approved` without review (expected 0);
  duplicate decisions rejected.

### 3.6 System

- **p50 and p95 latency** per stage (upload, ASR, extraction, retrieval, routing,
  filtering, composition, safety, API) and end-to-end; measure with
  `time.perf_counter`, report sample count, hardware, model names, cold/warm model
  state, interpolation method.
- **End-to-end failure rate:** runs ending in typed failure / total runs, with
  breakdown by error code.
- **Audit completeness** as above.
- No SLA/threshold is claimed until a baseline is measured.

## 4. Fixed Comparison Experiments

Run each on the frozen held-out test split (or documented subset for expensive
models). Report all numbers with denominators, config, seed, model versions, and
artifact path. **Do not invent results;** before execution, reports state "not yet
measured".

### Experiment 1 - RAG-assisted vs LLM-only

- **Question:** Does providing retrieved protocol excerpts improve groundedness and
  citation correctness of explanations?
- **Conditions:** A) LLM-only explanation; B) RAG-assisted explanation with required
  citations.
- **Controlled:** same cases, prompts (except context), model, generation settings,
  tool outputs.
- **Measures:** citation correctness, unsupported-claim count, rubric scores,
  omissions of disclaimer, latency.
- **Procedure:** run both, human-score with rubric, report per-item table + summary
  and disagreements.

### Experiment 2 - A* vs Dijkstra

- **Question:** Does A* reduce explored nodes/runtime while preserving optimal cost?
- **Conditions:** same synthetic graph, seeded source-target pairs (e.g., 20-50;
  include edge cases like adjacent, unreachable).
- **Controlled:** same weights, tie-breaking, hardware, repetition count.
- **Measures:** cost equality, explored nodes, runtime p50/p95.
- **Analysis:** report where A* does not help or is slower (small graphs overhead).

### Experiment 3 - Regex baseline vs LLM extraction vs hybrid

- **Question:** How do deterministic and LLM extractors compare on field accuracy
  and fabricated values?
- **Conditions:** regex, LLM, hybrid on same held-out cases.
- **Measures:** P/R/F1 per field, exact match, fabricated-value rate, missing-field
  accuracy, runtime/API calls.
- **Notes:** prompts tuned only on dev; report failure examples by category.

### Experiment 4 - Clean vs noisy audio

- **Question:** How does synthetic noise affect WER and downstream extraction?
- **Conditions:** clean vs noise-added subset of same clips at fixed SNR(s).
- **Measures:** WER per condition, extraction metrics using transcripts, drop in
  accuracy, examples.
- **Notes:** TTS synthetic audio is not real-world noise; state limitations.

### Experiment 5 - Complete vs incomplete descriptions

- **Question:** How do missing fields affect routing/recommendation/review flags and
  extraction safety?
- **Conditions:** complete vs incomplete subsets (same categories).
- **Measures:** missing-field detection, fabricated-value rate, cases routed, review
  escalation rate, end-to-end completion, flags.
- **Expected design property:** incomplete cases require review and never fabricate
  values; report actual observed counts.

## 5. Evaluation Harness Design

```text
scripts/run_evaluation.py      # CLI: --split test --out experiments/<run_id>
src/triage/evaluation/
    runner.py                  # loads split, runs pipeline, collects predictions
    asr_metrics.py             # WER
    extraction_metrics.py      # P/R/F1/missing/fabricated
    retrieval_metrics.py       # P@K/R@K/source correctness
    routing_metrics.py         # cost/explored/runtime, comparison
    agent_metrics.py           # tool-call, safety, audit
    system_metrics.py          # latency percentiles, failure rate
    report.py                  # summary JSON/markdown writer
```

- Artifacts: `experiments/<run_id>/` (gitignored) containing
  `config.json` (models, seeds, versions, hardware), `predictions.jsonl`,
  `metrics.json`, `report.md`.
- Track a small curated summary in docs only after execution, with run id and
  commit hash.
- Dashboard endpoint serves the latest measured `metrics.json`; absent -> explicit
  empty state.

## 6. Reproducibility and Integrity

- Freeze split hashes before runs; do not tune on test.
- Record: git commit, Python/package versions, OS/CPU/RAM, model IDs, seed,
  prompt version, chunk config, top-K, `LLM_PROVIDER`/model, whether real models were
  used, number of trials.
- Mocked tests in CI; real-model runs documented separately.
- Keep raw predictions/artifacts out of Git when large or containing audio; commit
  config + summary or store under `experiments/` per team policy (ignored by default).

## 7. Coverage and Quality Targets (Process, Not Results)

- Unit tests for every metric and rule; API tests for every endpoint; at least one
  integration test per tool; one full e2e workflow test with fakes.
- Tests must assert safety invariants (not just happy paths).
- No threshold like "WER must be < X" is set until a baseline is measured and
  supervisor agrees; document any threshold with rationale.

## 8. Reporting Template (Fill Only With Measured Values)

| Metric | Value | n | Config / model | Artifact |
|---|---:|---:|---|---|
| WER (clean) | TBD | TBD | model=..., device=... | experiments/... |
| WER (noisy) | TBD | TBD | ... | ... |
| Extraction macro-F1 (LLM) | TBD | TBD | provider/model=... | ... |
| RAG Precision@K | TBD | TBD | K=..., embedder=... | ... |
| A* explored nodes (mean) | TBD | TBD | graph V/E=... | ... |
| Dijkstra explored nodes (mean) | TBD | TBD | ... | ... |
| Tool-call accuracy | TBD | TBD | expected calls=... | ... |
| p50/p95 end-to-end latency | TBD | TBD | hardware=... | ... |
| Safety rule violations | TBD | TBD | checks=... | ... |

Cells remain "TBD" until a reproducible run produces them.
