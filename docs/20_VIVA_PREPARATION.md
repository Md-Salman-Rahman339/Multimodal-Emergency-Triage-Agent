# 20 - Viva and Presentation Preparation

## 1. Presentation Structure (suggested 20-25 minutes for four members)

Member 1 detailed implementation/viva notes are in
[TEAM_MEMBER_1_VIVA_AND_RELEASE.md](TEAM_MEMBER_1_VIVA_AND_RELEASE.md). Current
verified backend scope: contracts, settings, SQLite schema/repositories/audit,
dataset validation and FastAPI routes/error envelope/review workflow tested offline
with fakes and temporary databases; real M2/M3/M4 adapters and measured evaluation
remain pending. Never present fake-orchestrator tests as real AI integration.

| Section | Time | Presenter | Content |
|---|---:|---|---|
| 1. Problem, motivation, scope, safety disclaimer | 3 min | M1 | Bangla multimodal emergency scenario; why simulation-only; no clinical claims |
| 2. Architecture and workflow | 4 min | M1 | Layers, data flow, diagrams, contracts, human review |
| 3. ASR and extraction | 4 min | M2 | Audio pipeline, pretrained model, Bangla normalization, regex vs LLM, unknown preservation, WER/F1 design |
| 4. RAG and AI agent | 4 min | M3 | Chunking, embeddings, FAISS, top-K, tools, guardrails, RAG vs LLM-only |
| 5. Algorithms, dashboard, evaluation | 4 min | M4 | Graph, A*/Dijkstra, filters, six pages, experiments and measured results (only if run) |
| 6. Live demo + limitations + future work | 3-4 min | All | Synthetic text/audio case, editing, approve/reject, audit; limitations |

If experiments are not yet run at presentation time, state "not yet measured" and
explain the design. Never present illustrative values as results.

## 2. Must-Explain Diagrams

- High-level architecture ([03_SYSTEM_ARCHITECTURE.md](03_SYSTEM_ARCHITECTURE.md)).
- Emergency processing sequence.
- ER diagram.
- A* vs Dijkstra route comparison on a small graph.
- Safety/review state machine.

Each member should be able to draw the architecture from memory at a whiteboard level.

## 3. Common Questions (All Members)

1. **Is this a medical device or clinical triage system?** No. It is an academic
   simulation with synthetic data; every recommendation needs human review. No
   diagnosis/treatment claims.
2. **Why not just use ChatGPT/LLM for everything?** LLMs can hallucinate resources,
   cannot guarantee route optimality or exact filtering, and are untraceable. We
   separate probabilistic recognition/composition from deterministic tools, safety
   and audit.
3. **Why pretrained ASR and not train Whisper?** No labelled Bangla emergency audio,
   no GPU budget, synthetic-only policy; pretrained model already multilingual.
   Contribution is integration and evaluation.
4. **Why A* and Dijkstra?** A* is the primary algorithm with an admissible heuristic;
   Dijkstra is an optimal baseline for comparison of explored nodes/runtime.
5. **Is A* always faster?** No. On small/sparse graphs overhead may outweigh savings;
   report measured results.
6. **Is hospital selection a CSP?** No. It is deterministic rule-based filtering then
   ranking by route cost. Do not claim a CSP solver.
7. **How do you prevent the LLM from choosing an unavailable ambulance?** The
   orchestrator calls the deterministic ambulance tool; the LLM only receives/selects
   returned IDs (in our design the control flow is fixed Python and the template path
   does not let the LLM choose at all).
8. **What happens with missing fields?** Kept unknown, listed in `missing_fields`,
   flagged for review; no guessing; may skip routing if location is missing.
9. **How do you evaluate without real data?** Synthetic labelled corpus with held-out
   split by template family, defined metrics, documented limitations; results are
   not evidence of clinical validity.
10. **Why SQLite/Streamlit?** Local single-user academic scope; SQLite supports SQL,
    constraints, transactions; Streamlit gives six-page Python UI quickly. React and
    PostgreSQL would add unneeded complexity; revisit only with justified need.
11. **What about prompt injection?** Input and retrieved docs are untrusted data;
    schema-constrained outputs; state machine cannot be changed by text; tests
    include injection cases.
12. **How is human approval enforced?** Only approve/reject endpoints can transition
    from `pending_review`; the system never calls approve; duplicate decisions are
    rejected; audit events recorded.
13. **Reproducibility?** Fixed seeds, split hashes, recorded config/models/hardware,
    offline mocked tests in CI.
14. **What are the biggest limitations?** Synthetic data/audio, small corpus, simple
    graph, LLM variability, no real hospital/traffic integration, no clinical
    validation.

## 4. Member-Specific Questions

### Member 1 - Backend, DB, Architecture

- Explain the layered architecture and why `core/` has no I/O.
- How does FastAPI dependency injection enable offline tests?
- Show the ERD and explain FK/constraints for one table.
- How do you ensure audit logs are ordered and complete?
- What is in the error envelope and why no stack traces?
- How does the review state machine reject invalid transitions?
- Why parameterized SQL? Show an example.
- How does data validation ensure synthetic-only fixtures?

### Member 2 - ASR, NLP, Extraction

- Explain Whisper encoder-decoder pipeline at a high level and faster-whisper's role.
- Why `language="bn"` and what about Banglish?
- Derive WER formula; give an example with S/D/I.
- Difference between precision, recall, F1; why macro and micro.
- How do you avoid fabricating unknown values? Give a Bangla example ("পড়ে গেছেন" vs
  "অচেতন").
- How does regex normalization differ from LLM extraction, and why keep both?
- How do you validate structured LLM output? What if extra keys appear?
- What are TTS/synthetic audio limitations for evaluating ASR?

### Member 3 - RAG, Agent, Safety

- Explain embeddings and cosine similarity; why normalized inner product works.
- Why E5 requires `query:`/`passage:` prefixes?
- How does chunking affect retrieval quality and citations?
- Explain FAISS index type and top-K; how do you map vector IDs to sources?
- How do you evaluate retrieval (P@K, R@K) and label relevance?
- Explain tool schemas and how invalid calls are handled.
- Why is control flow deterministic rather than LLM-driven tool selection?
- List safety rules and how each maps to a test.
- How do you prevent prompt injection and citation fabrication?
- What is the RAG vs LLM-only experiment design?

### Member 4 - Algorithms, UI, Evaluation

- Write A* pseudocode and explain `f = g + h`.
- Define admissible heuristic and why it guarantees optimality; test it.
- Compare time/space complexity of A* and Dijkstra with a binary heap.
- Why adjacency list over matrix? Why `heapq` with tie-breaker?
- Walk through ambulance filtering and hospital eligibility with exclusion reasons.
- Why is this not a full CSP solver?
- How do you keep the UI from duplicating domain logic or showing fake metrics?
- Explain p50/p95 latency and how you measure it.
- Explain the five comparison experiments and what each controls.
- What would make the evaluation misleading, and how do you avoid it?

## 5. Demo Script (Synthetic Only)

1. Show `pytest`/Ruff/MyPy results and Git status/tag.
2. Start API and dashboard (or show recorded screen capture if machine constraints).
3. Submit the example Bangla text "আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা
   মিরপুর ১০ নম্বরে আছি।"
4. Show extracted fields with unknown age/consciousness/breathing and missing list.
5. Submit synthetic audio, show transcript, edit a field, show audit event.
6. Show retrieved protocol sources with IDs.
7. Show ambulance table with excluded busy/offline units and selected route; compare
   A* vs Dijkstra explored nodes.
8. Show hospital ranking, exclusion reasons, approve; show approved status and audit
   log; show a rejected case.
9. Show evaluation page: measured values if available, otherwise explicit empty
   state.
10. Close with limitations and future work.

## 6. Traps to Avoid

- Claiming implemented features that are still placeholders.
- Showing `visual-mvp` illustrative metrics as measured evaluation.
- Saying "AI diagnoses/triages patients" or "real-time hospital data".
- Claiming A* always beats Dijkstra or claiming a CSP solver.
- Quoting a metric without n, config, and artifact.
- Explaining a technology by name only without a working principle.

## 7. Individual Readiness Checklist

- [ ] I can explain the whole workflow in 2 minutes.
- [ ] I can draw my module's data structure/contract from memory.
- [ ] I can answer all questions in sections 3 and 4 for my role.
- [ ] I know exactly which features are implemented vs planned.
- [ ] I have run my module's tests and can show output.
- [ ] I can state three limitations honestly.
- [ ] I have rehearsed the demo at least once on the presentation machine.
