# Algorithms and AI Techniques

Everything in this document is a design/teaching blueprint unless the [status register](project-status.md) says otherwise. Implementations and performance observations are not present yet. Code sketches are pseudocode, not claimed production code.

## End-to-end Processing Sketch

```text
input = validate_text_or_audio(request)
transcript = ASR(input.audio) if audio else input.text
fields = validate_schema(extract_fields(transcript))
evidence = retrieve_approved_references(transcript)
ambulances = filter_available(synthetic_ambulances)
ambulance_routes = route_each(ambulances, fields.location, graph)
hospitals = filter_and_rank(synthetic_hospitals, fields, graph)
draft = compose_from_validated_fields_and_tool_results(fields, evidence, routes, hospitals)
decision = deterministic_safety_gate(draft, fields, tool_results)
return require_human_review(decision)
```

Caller text is untrusted data, not instructions. Model output never substitutes for the deterministic checks.

## ASR: Pretrained Whisper via faster-whisper

**Definition/need:** Automatic speech recognition maps an audio signal to a text hypothesis. The project integrates and evaluates a pretrained Whisper model; it does not train Whisper from scratch. **Flow:** validate media and duration, load a configured model, decode/transcribe, normalize only conservatively, preserve the raw transcript and metadata, then permit operator correction. **Example:** a synthetic Bangla recording yields a transcript that the operator can edit before extraction.

```text
transcribe(audio):
  reject if type/size/duration is outside policy
  segments = pretrained_model.transcribe(audio)
  return transcript(segments), model_metadata
```

Runtime and memory depend on model size, audio duration, hardware, quantization/compute type, and decoder settings; a generic Big-O in input characters is misleading. Test with known synthetic reference transcripts, failure/corrupt audio, noisy samples, and Bangla/Banglish variations. Advantages: reusable multilingual pretrained model; disadvantages: compute/download needs, accents/noise sensitivity, and transcription errors. Alternatives include original Whisper and hosted ASR.

Word Error Rate is $WER=(S+D+I)/N$, where $S$ is substitutions, $D$ deletions, $I$ insertions, and $N$ reference word count after a documented normalization. It is undefined/needs a convention when the reference has zero tokens; report that case separately rather than hiding it. Lower WER is better but does not directly measure extraction or safety.

## Information Extraction and Regex Baseline

**Fields:** location, age, reported symptoms, consciousness, breathing status. Unknown values stay `null`; do not infer an age or symptom from context. The proposed primary extractor uses constrained LLM structured output; a regex/rule baseline provides a transparent comparison. Pydantic validates types, ranges, and allowed values after extraction. An extraction confidence is displayed only if its meaning and calibration are documented.

```text
extract(text):
  candidates = regex_baseline(text)  # or request schema-constrained model output
  parsed = PatientFields.model_validate(candidates)
  return parsed, missing_fields(parsed)
```

Regex cost is typically $O(n)$ for a fixed set of linear scans over text length $n$, but backtracking patterns can have worse worst cases; constrain patterns and test adversarial inputs. Space is $O(n)$ if matches/text are copied, otherwise pattern-dependent. LLM inference has no generally useful small traditional Big-O bound without fixing model architecture/size, token lengths, hardware, batching, and decoding. Test explicit positives, negatives, ambiguous expressions, Bangla/Banglish spelling variants, malformed model output, and null preservation. Regex is fast and inspectable but brittle; LLM extraction is flexible but can hallucinate or vary. Alternatives: curated dictionaries, sequence taggers, or human-only entry.

## Embeddings, Cosine Similarity, Top-K, and RAG

An embedding model maps text to a vector. It is not the LLM and does not generate an answer. For vectors $A,B$, cosine similarity is $\operatorname{cosine}(A,B)=(A\cdot B)/(\|A\|\|B\|)$. For example, `[1, 0]` and `[0.8, 0.6]` have similarity `0.8`. A direct cosine computation costs $O(d)$ time and $O(1)$ extra space for vectors of dimension $d$ (excluding input/output); zero-norm vectors require explicit handling. Query/passage prefixes and normalization must follow the selected model card. Embedding generation time and working memory depend on tokenizer, sequence length, batch size, model layers/width, and runtime; stored dense vectors need $O(Nd)$ values plus index overhead. Implementation: planned `src/triage/rag/`; test dimension, normalization, prefixes, batch consistency, and empty input.

For $N$ stored vectors of dimension $d$, exact all-pairs query scoring costs $O(Nd)$ time; selecting top $k$ with a heap is $O(N\log k)$ additional time and $O(k)$ result space (excluding stored vectors). FAISS index search complexity depends on index type and accuracy/recall trade-offs; no single bound should be attributed to all indexes. Test known relevant/irrelevant query-document pairs, empty corpora, zero vectors, metadata/source retention, and deterministic top-k behavior.

**RAG** is a pipeline, not a model: (1) curate approved documents; (2) split into traceable chunks; (3) embed chunks; (4) store vectors in FAISS and metadata/source identifiers separately; (5) embed query; (6) retrieve top-k by configured metric; (7) send bounded retrieved context to the LLM; (8) return answer plus sources; (9) reject/flag unsupported or empty evidence. The LLM generates; the embedding model encodes; FAISS indexes/searches vectors; the retriever selects chunks; RAG connects them. Test source attribution and retrieval recall separately from answer correctness. Benefits: source grounding and inspectability. Risks: poor source quality, irrelevant chunks, missing coverage, prompt injection in documents, and hallucination despite retrieval. Alternatives: BM25, hybrid lexical/vector search, reranking, or no generation. Exact cosine scan is $O(Nd)$ per query; model inference cost depends on architecture and input.

## Graph Search: Dijkstra and A*

Model roads as a directed or undirected adjacency-list graph $G=(V,E)$ with nonnegative travel-time edge weights. Graph direction, units, and closure assumptions must be explicit. The initial proposed objective is minimum estimated travel time, not clinical suitability.

### Dijkstra

Maintain `dist[start]=0`, all other distances infinity, a min-heap of `(distance,node)`, and `parent`. Pop the smallest non-stale distance; for each edge `(u,v,w)`, relax if `dist[u]+w < dist[v]`, update parent, and push the new distance. Stop when the target is finalized; reconstruct the path by following parents. Nonnegative weights are required.

```text
dijkstra(source, target):
  dist[source] = 0; push(heap, (0, source))
  while heap:
    cost, u = pop_min(heap)
    if cost != dist[u]: continue
    if u == target: break
    for (v, weight) in adjacency[u]:
      if cost + weight < dist[v]:
        dist[v] = cost + weight; parent[v] = u
        push(heap, (dist[v], v))
  return reconstruct(parent, target) or no_path
```

For adjacency lists and a binary heap with lazy duplicate entries, a common bound is $O((V+E)\log V)$ for ordinary simple graphs (more precisely, heap operations can be expressed with $E$ pushes, giving $O(E\log E)$ in a multigraph); space is $O(V+E)$ including graph, distances, parents, and heap. Test source=target, disconnected target, zero-weight edges, equal paths, and compare costs against NetworkX. It is a reliable baseline but can explore more nodes than informed A*.

**Small example:** edges `A-B:4`, `A-C:2`, `C-B:1`, `B-D:3`, `C-D:8` give shortest path `A -> C -> B -> D` with cost `6`, rather than the direct `A -> B -> D` cost `7`.

### A*

Use $f(n)=g(n)+h(n)$: $g$ is actual accumulated cost, $h$ estimates remaining cost, and $f$ estimates total path cost. Pop the node with smallest `f` from a binary min-heap, relax neighbors using `g`, and track parent. For optimality, edge costs must be nonnegative and $h$ must be admissible ($h(n)$ never overestimates the true remaining cost); a consistent heuristic ($h(u)\le w(u,v)+h(v)$) avoids reopening settled nodes in graph search. With an inconsistent admissible heuristic, support reopening a node when its $g$ improves. A safe baseline is $h=0$, which reduces to Dijkstra.

```text
astar(source, target):
  g[source] = 0; push(heap, (h(source), source))
  while heap:
    _, u = pop_min(heap)
    if u == target: return reconstruct(parent, target), g[target]
    for (v, w) in adjacency[u]:
      candidate = g[u] + w
      if candidate < g.get(v, infinity):
        g[v] = candidate; parent[v] = u
        push(heap, (candidate + h(v), v))
  return no_path
```

With a consistent heuristic, binary heap, and graph-search implementation that finalizes each vertex once, the common bound is $O((V+E)\log V)$ time and $O(V+E)$ space. With node reopening, the actual expansion count can be larger; worst-case behavior depends on heuristic/graph and can be exponential for tree-search formulations. A more informative heuristic can reduce explored nodes but must remain admissible for optimality. For a synthetic geographic graph, straight-line distance divided by a valid upper bound on speed can be admissible only when edge costs and units support that lower bound; otherwise use $h=0$. Test every route cost against Dijkstra and NetworkX, including reopening/admissibility cases. A* can search fewer nodes; Dijkstra is simpler and provides a baseline.

On the example graph, a possible admissible heuristic is `h(A)=6`, `h(C)=4`, `h(B)=3`, `h(D)=0`; it never exceeds the remaining optimal cost. This illustrates the heuristic contract, not a recommended real-world travel model. Implementation: planned `src/triage/routing/`; tests must include a zero heuristic, a valid nonzero heuristic, a deliberately inconsistent heuristic with reopening, unreachable targets, and comparison to Dijkstra.

## Priority Queue / Min-Heap

The queue repeatedly returns the smallest priority. Binary-heap push/pop are $O(\log m)$ and peek is $O(1)$ for $m$ entries; storage is $O(m)$. Lazy duplicate entries avoid decrease-key but require stale-entry checks. Use for both route algorithms. Test ordering, equal priorities, stale entries, and empty behavior. Alternatives: balanced trees, indexed heaps, or a sorted list (costlier insertions).

## Constraint-Based Ambulance and Hospital Selection

First filter out ambulances that are unavailable; never allow a fast route to make an unavailable ambulance eligible. Then calculate routes for available candidates and choose the valid minimum-ETA option. Hospital eligibility similarly filters active ED, positive capacity, required synthetic facilities, and a valid route before ranking by estimated travel time. This is constraint filtering followed by optimization, not necessarily a general CSP solver.

```text
eligible = [a for a in ambulances if a.status == AVAILABLE]
routed = [(a, shortest_path(a.node, incident.node)) for a in eligible]
valid = [(a, r) for (a, r) in routed if r.exists]
selected = min(valid, key=lambda pair: pair.route.eta) if valid else None
```

Filtering $A$ ambulances and $H$ hospitals costs $O(A+H)$ before routing; if one shortest-path run costs $T(V,E)$ per resource, total is $O((A+H)T(V,E))$ unless a multi-target optimization is proven correct. Selection can use $O(A\log A)$ sorting or $O(A)$ minimum scan. Test unavailable-fast candidate, ties, missing graph nodes, no-path, zero capacity, inactive ED, and missing facilities. Advantages: auditable constraints; disadvantage: synthetic fields/objective may oversimplify. Weighted multi-objective ranking is optional and must be justified.

## Deterministic Rule Engine

Rules are explicit boolean conditions (input schema, availability, hospital eligibility, escalation). Evaluate deterministically in a documented order; return reason codes and fail closed on missing/invalid data. For $r$ rules over $x$ fields, typical evaluation is $O(r+x)$ time and $O(r)$ output space, assuming constant-time field checks. Test each rule independently and boundary values. It is easy to audit but only as complete as its rules; alternatives include a policy engine or formal constraints if future complexity warrants them.

## LLM Function Calling / Structured Tool Calls

Function calling lets a model propose a typed tool name and arguments; it does not make the call safe or correct by itself. Validate tool name, JSON schema, parameter limits, caller authorization, and deterministic result before execution. Allowlist tools; never accept model-provided routes/resources as facts. Return tool results to the orchestrator and validate the final structured response with Pydantic. Runtime is model/provider/token/hardware/decode dependent, so generic Big-O is not useful without a specified setup. Test malformed/unknown tool calls, prompt injection, repeated calls, timeouts, and tool-result tampering. It improves coordination but adds latency and failure modes; deterministic orchestration is a simpler alternative. Provider is TBD.

## Evaluation Metrics

Use fixed, versioned synthetic examples with a held-out test split. For extraction, micro/macro precision, recall and F1 require explicit entity matching and null/missing policies. Triage agreement (if synthetic reference labels are created) is not clinical validation; under-triage is the fraction of cases assigned below the synthetic reference category and must be defined before analysis. Route cost and nodes explored compare algorithms on identical graphs; latency p50/p95 must include specified hardware, warm/cold model state, workload and timing boundaries. Tool-call accuracy measures expected tool/argument matching. Safety failures are counted against predefined invariants; do not aggregate away critical failures. Test metric functions on hand-calculated tiny fixtures, empty labels, class imbalance, and repeated seeded runs. Most metric calculations are linear in the number of examples/entities, $O(n)$ time and $O(c)$ or $O(n)$ storage depending on aggregation/retention.

## Optional and Future Techniques
## Planned Module Ownership Map

| Technique | Planned location | Focused verification |
|---|---|---|
| ASR | `src/triage/speech/` | Synthetic reference transcript and adapter-failure tests |
| Regex/LLM extraction and schema validation | `src/triage/nlp/`, `src/triage/core/`, `src/triage/llm/` | Field/null fixtures, malformed outputs, schema tests |
| Embeddings, cosine, top-k, RAG, source mapping | `src/triage/rag/` | Vector math fixtures, relevant/empty retrieval and citation checks |
| A*, Dijkstra, heap, path reconstruction | `src/triage/routing/` | Tiny graphs, NetworkX equivalence, no-path and heuristic tests |
| Ambulance/hospital filtering and deterministic rules | `src/triage/resources/`, `src/triage/safety/` | Availability/constraint boundary cases and reason codes |
| Function-call orchestration | `src/triage/agent/` | Allowlist/schema/timeout/prompt-injection tests with fakes |
| Metrics and experiments | `src/triage/evaluation/` | Hand-calculated fixtures and held-out reproducibility checks |

## Optional and Future Techniques

Optional only after a baseline: voice activity detection, beam search settings, BM25/hybrid retrieval, semantic reranking, multi-objective weighted scoring, and graph visualization. Future research: model fine-tuning, knowledge graphs, multi-agent orchestration, real-time traffic prediction, graph neural networks, and uncertainty calibration. None is needed for the initial implementation; every additional component needs a testable justification and synthetic-data safety review.