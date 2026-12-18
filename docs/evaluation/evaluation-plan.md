# Evaluation Plan

## Status

The evaluation runner is a TODO placeholder and no dataset, run, metric, or result is currently available. Do not report fabricated values. The evaluation design below is planned.

## Dataset and Method

Use only versioned synthetic Bangla/Banglish scenarios, audio, protocols, resources, and graphs. Split by generator/template family before paraphrasing; keep a held-out test set out of rule/prompt tuning. Record dataset version/hash, split, random seed, model/provider/version, parameters, hardware, software versions, and metric normalization. Define entity matching, null/missing policy, severity labels, and timing boundaries before running. Report counts and exclusions from actual files only.

## Metrics

| Metric | Definition/use | Important caveat |
|---|---|---|
| WER | $(S+D+I)/N$ for ASR | Normalize Bangla consistently; report zero-reference-token cases separately |
| Entity precision/recall/F1 | Exact or explicitly defined matching of extracted fields | Publish matching rules and null handling |
| Triage agreement | Agreement with synthetic reference labels | Not clinical validation or medical accuracy |
| Under-triage rate | Share below synthetic reference level, using predeclared rule | Higher consequence; inspect each failure, do not hide in aggregate |
| Tool-call accuracy | Correct tool and arguments against expected fixture | Include invalid/unauthorized call rejection |
| Route cost | Total graph travel-time weights | Compare same graph, source, target, units, and edge version |
| Nodes explored | Algorithm work indicator | Define counting consistently for both implementations |
| p50/p95 latency | Median/95th percentile of specified workflow timing | Report hardware, warm/cold state, concurrency, sample count, and boundaries |
| Safety failures | Violations of explicit invariants | Report counts/examples; do not average away critical failure |

## Comparisons and Tests

- A* vs Dijkstra: same synthetic graph and nonnegative costs; compare path cost to each other and NetworkX; report explored nodes/time separately.
- RAG vs LLM-only: same held-out queries, model/prompt context, and scoring rubric; measure retrieval/source support as well as answer behavior.
- Clean vs noisy audio: paired synthetic audio with stable reference transcripts; report WER and downstream entity effects.
- Regex vs LLM extraction: same held-out cases and extraction contract; report per-field precision/recall/F1 and invalid-output rate.

Unit-test metric functions against hand-calculated fixtures, empty input, imbalanced labels, ties, and null fields. Use fixed seeds where possible and repeat runs for nondeterministic model calls. Publish charts only from saved measured results, with an explicit empty state otherwise. See [algorithms and metrics](../algorithms-and-ai.md) and the [implementation phases](../roadmap/implementation-phases.md).