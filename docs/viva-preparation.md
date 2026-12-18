# Presentation and Viva Preparation

All answers describe the **planned design** unless they explicitly mention current repository status. The current code is a scaffold; no ASR, RAG, routing, API, database, or dashboard workflow has been measured or demonstrated yet.

## Two-minute Introduction

“Our project, Multimodal Emergency Triage Agent, is an academic simulation exploring how Bangla text or audio can be transformed into structured, reviewable information. The planned workflow transcribes audio with a pretrained Whisper model, extracts fields such as location and reported symptoms while preserving unknown values, retrieves source-linked reference passages, and uses deterministic graph algorithms and constraints to rank only eligible synthetic resources. A bounded agent coordinates tools but cannot invent routes or override safety rules. An operator must review recommendations, and the workflow is designed to produce audit events. We use synthetic scenarios, road graphs, ambulances, and hospitals only. The project is not clinically validated and cannot diagnose or dispatch. The repository currently contains a scaffold and documentation; implementation and evaluation are future work.”

## Five-minute Technical Outline

1. State scope and synthetic-only safety boundary.
2. Walk through text/audio intake, transcript correction, structured extraction, unknowns, and Pydantic validation.
3. Explain retrieval: approved chunks, multilingual embeddings, FAISS top-k, metadata citations, bounded LLM context.
4. Explain deterministic operations: availability first, A*/Dijkstra route comparison, hospital constraints then ETA ranking.
5. Explain human approval, audit records, typed failures, and evaluation methodology.
6. Close with current scaffold status and limitations; do not imply measured quality.

## Viva Questions and Answers

### Project Fundamentals

1. **What problem does the project explore?** A safe, reviewable simulation for processing incomplete Bangla emergency descriptions and coordinating AI with deterministic algorithms; it does not solve real dispatch.
2. **Why is this not a conventional chatbot?** The design uses typed contracts, source retrieval, deterministic resource constraints, graph search, explicit unknowns, and human review instead of relying on free-form generation alone.
3. **What is multimodal here?** Text and audio are the planned input modes; output includes structured fields and simulated resource/routing data.
4. **What is the current implementation status?** Scaffold only: package initializers, TODO app/scripts, dependency metadata, docs, and one import smoke test.

### System Architecture

5. **Name the six layers.** Presentation, API, AI processing, algorithm engine, agent orchestration/safety, and storage.
6. **Why use modular architecture?** It isolates model/network adapters from deterministic domain logic and permits offline fakes and focused tests.
7. **How should modules communicate?** Through typed contracts and injected interfaces, not direct cross-layer framework calls.
8. **What happens when a dependency fails?** Return a typed safe failure, preserve pending state, and require correction/review rather than fabricate success.

### AI and NLP

9. **What fields are extracted?** Location, age, reported symptoms, consciousness, and breathing status; unknowns remain null.
10. **Why keep a regex baseline?** It is a transparent and inexpensive comparator, though brittle for spelling variation and context.
11. **What does Pydantic add?** Runtime parsing/validation of structured fields and API contracts; it does not establish that the facts are true.
12. **Can an LLM determine the route?** No. It may coordinate an allowlisted tool; deterministic graph code computes paths and costs.

### ASR

13. **What is ASR?** Automatic speech recognition converts an audio signal into a text hypothesis.
14. **Are you training Whisper?** No. The plan is to integrate and evaluate a pretrained Whisper model through faster-whisper.
15. **Define WER.** $(S+D+I)/N$: substitutions, deletions, insertions divided by reference word count after documented normalization.
16. **Why might WER be insufficient?** It measures transcript token differences, not whether extracted entities or safety outcomes are correct.

### RAG

17. **What is RAG?** Retrieval-augmented generation retrieves evidence and supplies it to a generator with sources.
18. **Distinguish embedding model, vector index, retriever, and LLM.** Embedding model encodes text; index searches vectors; retriever chooses passages; LLM generates a response.
19. **What does cosine similarity measure?** Normalized vector dot product, indicating directional similarity; it is not proof of factual relevance.
20. **How will unsupported retrieval be handled?** Return an explicit no-evidence result and avoid fabricated citations or conclusions.

### Graph Algorithms and Data Structures

21. **What is Dijkstra's requirement?** Edge weights must be nonnegative for its standard shortest-path correctness.
22. **What is A*'s evaluation function?** $f(n)=g(n)+h(n)$, actual cost so far plus estimated remaining cost.
23. **What is an admissible heuristic?** It never overestimates the true remaining cost; with required graph-search assumptions it supports optimality.
24. **What is consistency?** $h(u)\le w(u,v)+h(v)$ for each edge; it avoids reopening finalized nodes in standard graph search.
25. **When does A* become Dijkstra?** When $h(n)=0$ for every node.
26. **Why compare A* to Dijkstra?** Dijkstra is an uninformed baseline; equal optimal costs test correctness, and explored-node counts compare search effort.
27. **State a common heap complexity bound.** For adjacency lists, binary heap, nonnegative weights, and ordinary graph implementations, commonly $O((V+E)\log V)$ time and $O(V+E)$ space; details vary with lazy duplicates and multigraphs.
28. **What is a priority queue?** A structure that returns the item with smallest (or largest) priority; binary-heap push/pop are logarithmic in queue size.

### Resource Selection and Database

29. **How is an ambulance selected?** Filter unavailable units first, calculate valid routes for remaining candidates, then select minimum ETA.
30. **How are hospitals ranked?** First require active ED, positive capacity, required synthetic facilities, and a valid route; then rank eligible hospitals by the defined objective.
31. **Is that a CSP solver?** Not necessarily; it is explicit constraint filtering followed by optimization.
32. **Why SQLite?** Local relational storage is adequate for an initial offline academic simulation and requires no separate service.
33. **Where do FAISS vectors and citations live?** Vectors in a rebuildable FAISS index; source/document metadata separately for traceability.

### API, Frontend, Testing, and Evaluation

34. **What is FastAPI's role?** The planned REST boundary for validating requests and coordinating application services.
35. **Why Streamlit?** It is a lightweight Python dashboard for a student demonstration; no separate frontend stack is justified initially.
36. **What are the six planned pages?** Control Center, Input/Audio, Extraction, Routing, Hospital Recommendation, and Evaluation.
37. **How do you prevent fake evaluation values?** Show an empty state until a real run has versioned data/config and measured artifacts.
38. **What is a held-out test set?** Data not used to tune rules/prompts, reserved for final evaluation to reduce leakage.
39. **What is under-triage rate?** A predefined rate of cases assigned below synthetic reference labels; this is not clinical validation.
40. **What do p50 and p95 latency mean?** Median and 95th percentile of measured elapsed time with hardware, model state, and timing boundaries documented.

### Security, Safety, Complexity, and Future Work

41. **How do you handle prompt injection?** Treat user and retrieved content as data, allowlist tools, validate arguments/results, and keep deterministic policies outside model control.
42. **Why human review?** Model, ASR, and data uncertainty can be consequential; the simulation gates important outputs on an operator decision.
43. **Why is the project not clinically validated?** Synthetic data and academic testing cannot demonstrate clinical safety, representativeness, or regulatory compliance.
44. **Why is there no generic Big-O for LLM inference here?** Runtime depends on model architecture/size, token lengths, hardware, batching, and decoding setup.
45. **What does $O(Nd)$ represent in exact vector search?** Scoring $N$ vectors of dimension $d$ for one query, before top-k selection.
46. **What is a key evaluation risk?** Leakage from templates/near duplicates between development and held-out data.
47. **What would you implement first?** Shared Pydantic contracts and focused offline tests, then deterministic graph/resource modules; this creates stable interfaces for parallel work.
48. **What is a reasonable future enhancement?** A measured retrieval reranker or calibrated uncertainty study, only after a transparent baseline and justified synthetic evaluation.

## Presentation Cautions

State explicitly which features are only planned. Do not claim accuracy, response time, clinical value, deployment readiness, or a completed dashboard. Separate a technical algorithm comparison from clinical evidence. Provide the test split, data-generation process, model/config versions, and measured artifacts whenever reporting any result.