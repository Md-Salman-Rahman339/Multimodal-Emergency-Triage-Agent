# 23 - Team Member 3 Guide

## Role: RAG, AI Agent, Protocol Retrieval and Safety Engineering

**Name:** [Full Name]  
**Estimated effort:** 92-112 person-hours  
**Primary ownership:** `src/triage/rag/`, `src/triage/agent/`, `src/triage/safety/`,
`data/protocols/`, retrieval/agent/safety evaluation helpers.

## 1. Responsibilities

1. Research/design RAG architecture; curate approved synthetic/educational protocol
   documents with provenance.
2. Implement loading, heading-aware chunking, multilingual-e5 embeddings, FAISS index
   build/load, top-K retrieval with cosine similarity and source metadata.
3. Evaluate retrieval (Precision@K, Recall@K, attribution correctness).
4. Integrate retrieved sources with the agent and optional LLM composition.
5. Implement deterministic orchestration and allowlisted tools with Pydantic schemas.
6. Implement safety rules, escalation policy, review gating, and audit event
   generation through M1's storage interface.
7. Ensure the LLM never decides routes, availability, eligibility or safety.
8. Compare RAG-assisted vs LLM-only explanations.
9. Write tests for retrieval, agent tools, safety invariants and injection.

## 2. Learning Prerequisites (in order)

1. Python, typing, JSON, Pydantic - https://docs.python.org/3/tutorial/,
   https://docs.pydantic.dev/latest/
2. LLM fundamentals: tokens, context, structured outputs/function calling -
   https://platform.openai.com/docs/ (concepts; provider-neutral code)
3. Embeddings and sentence similarity - https://sbert.net/
4. multilingual-e5 model card/prefix conventions -
   https://huggingface.co/intfloat/multilingual-e5-base
5. Vector search/FAISS index types and search - https://faiss.ai/
6. NumPy arrays/normalization - https://numpy.org/doc/
7. RAG concepts (retrieve then generate, grounding, citations).
8. Prompt injection and guardrail principles; human-in-the-loop design.
9. pytest property-style invariant tests.

Learn cosine/embeddings and FAISS before writing the retriever; learn safety
invariants before the orchestrator.

## 3. Technologies You Own

Sentence Transformers, intfloat/multilingual-e5-base, FAISS CPU, NumPy, Pydantic,
Markdown corpus, pytest, optional cross-encoder/BM25 only as documented future work.

## 4. Expected Files

```text
src/triage/rag/
    __init__.py
    chunker.py
    embedder.py
    faiss_store.py
    retriever.py
src/triage/agent/
    __init__.py
    schemas.py
    tools.py
    orchestrator.py
    prompts.py
src/triage/safety/
    __init__.py
    rules.py
    escalation.py
    review.py
src/triage/evaluation/
    retrieval_metrics.py
    agent_metrics.py
scripts/build_index.py
data/protocols/*.md
data/protocols/provenance.json
tests/unit/test_rag.py
tests/unit/test_agent.py
tests/unit/test_safety.py
docs/11_RAG_IMPLEMENTATION.md
docs/13_AI_AGENT_DESIGN.md
docs/14_SAFETY_ENGINEERING.md
```

## 5. Input/Output Contracts

- **Inputs:** `PatientFields`, `TranscriptResult` (M2); `RouteResult`,
  `AmbulanceRecommendation`, `HospitalRecommendation` types (M4); repositories/audit
  protocols (M1); config/settings.
- **Outputs:** `list[RetrievedChunk]`; `OrchestrationResult` with
  `RecommendationDraft`, `SafetyResult`, `requires_review`, audit events; tool
  registry consumed by API/tests.
- **Rule:** your orchestrator accepts interfaces, never concrete FastAPI/Streamlit/DB
  modules; import protocols from `core`/interfaces.

## 6. Implementation Steps

### Step 1 - Protocol corpus

1. Write 5-10 short original educational/synthetic Markdown docs with headings and
   clear scope; record provenance (source, permission/license, approval status,
   checksum). No copyrighted operational protocols without permission.
2. Confirm corpus with supervisor/team; document approval state.

### Step 2 - Chunking and embeddings

1. `chunker.py`: heading-aware split, budget/overlap, stable `doc_id::cNNNN` IDs,
   metadata, deterministic; tests.
2. `embedder.py`: E5 prefixes, normalization, batching, injectable model; fake
   deterministic embedder for tests.
3. `faiss_store.py`: `IndexFlatIP`, save/load with metadata/chunk-id alignment,
   dimension checks, empty-index handling; tests with fake vectors.
4. `retriever.py`: query validation, top-K bounds, metadata mapping, no-result path;
   tests.
5. `scripts/build_index.py`: approved docs -> chunks -> embeddings -> index+meta;
   record corpus checksum; output gitignored.

### Step 3 - Retrieval evaluation

1. Build labelled query set (30-60) from dev scenarios with relevance rubric;
   second-member review sample.
2. `retrieval_metrics.py`: P@K, R@K, MRR optional, citation correctness; hand-calc
   tests.
3. Run on dev; inspect failures; report with K/model/chunk config.

### Step 4 - Tools and orchestrator

1. Define tool schemas (`TranscribeAudioArgs`, `ExtractFieldsArgs`,
   `RetrieveProtocolsArgs`, `FindAmbulancesArgs`, `RecommendHospitalsArgs`,
   `ValidateSafetyArgs`).
2. Implement `ToolRegistry.run(name, args)` with allowlist, validation, timeout,
   typed failures, audit hooks.
3. Wrap M2/M4 services as tools (fakes in tests).
4. Implement `orchestrator.py` fixed control flow (see
   [13_AI_AGENT_DESIGN.md](13_AI_AGENT_DESIGN.md)); deterministic template
   composition default; optional LLM explanation behind config with post-validation
   and fallback.
5. Tests: full offline pipeline, missing location, no eligible resources, tool
   failure, invalid args, invented citations, injection.

### Step 5 - Safety

1. Implement predicates for SR rules (see
   [14_SAFETY_ENGINEERING.md](14_SAFETY_ENGINEERING.md)); return `SafetyResult`
   flags/requires_review/blocked.
2. Review state machine helpers (may live in storage/service; coordinate with M1).
3. Audit events at each stage through `AuditRepository`; no-op/fake in unit tests.
4. Tests for each rule/invariant, property-style over resource results, injection.

### Step 6 - RAG vs LLM-only experiment

1. Define 10-20 tasks + rubric; run both conditions with same model/tool outputs;
   human-score; report raw judgements and agreement. Do not invent scores.

## 7. Testing Responsibilities

- Chunker determinism, chunk metadata, embedder normalization, FAISS round-trip,
  retrieval ordering, no-result handling (fake embedder in CI).
- Tool registry validation/failures, orchestrator control flow, template composition.
- Safety rules SR-01..SR-21 (as applicable), injection fixtures, citation checks.
- Retrieval/agent metrics hand-calculated tests.
- No network in default tests; real embedding/LLM tests marked slow/optional.
- `ruff`, `ruff format --check`, `mypy`, `pytest`.

## 8. Documentation Responsibilities

- `11_RAG_IMPLEMENTATION.md`: corpus, chunk settings, model, index layout, metrics.
- `13_AI_AGENT_DESIGN.md`: tool schemas, control flow, prompts, failure handling.
- `14_SAFETY_ENGINEERING.md`: rules, mapping to tests, limitations.
- Provenance and approval status of protocol documents.
- Update `project-status.md` only after verified implementation; report measured
  retrieval/agent results with config/n.

## 9. Integration Responsibilities

- Publish tool schemas early so M4 implements compatible services and M1 exposes
  orchestrator via API.
- Provide fakes for retriever/LLM/tools for integration tests.
- Agree audit event types/payloads with M1.
- Coordinate location-node and required-facility rules with M4 (deterministic source,
  never LLM).
- Support M1's `/api/evaluation/summary` and M4's dashboard for retrieval/agent/safety
  metrics.

## 10. Task List (Personal)

| ID | Task | Est. hrs | Depends |
|---|---|---:|---|
| M3-01 | Protocol corpus + provenance | 8-10 | scope |
| M3-02 | Chunker + tests | 4-6 | M3-01 |
| M3-03 | Embedder + fake + tests | 4-6 | M3-01 |
| M3-04 | FAISS store + tests | 6-8 | M3-03 |
| M3-05 | Retriever + tests | 4-6 | M3-04 |
| M3-06 | Retrieval labels/metrics | 6-8 | M3-05 |
| M3-07 | Tool schemas + registry | 8-10 | contracts |
| M3-08 | Orchestrator template path | 8-10 | M3-05, M2/M4 fakes |
| M3-09 | Optional LLM composition + validation | 6-8 | M3-08 |
| M3-10 | Safety rules + tests | 10-14 | M3-08 |
| M3-11 | Audit integration + tests | 4-6 | M1 audit |
| M3-12 | RAG vs LLM-only experiment | 6-8 | M3-09 |
| M3-13 | Docs + viva/integration support | 8-10 | all |

## 11. Presentation and Viva

Explain embeddings, cosine similarity, E5 prefixes, chunking, FAISS, top-K, source
attribution, retrieval metrics, tool schemas, why control flow is deterministic,
safety rules mapped to tests, prompt injection, human review enforcement, and the
RAG vs LLM-only design.

## 12. Definition of Done

- Corpus approved with provenance; index builds deterministically; retrieval returns
  sources.
- Orchestrator works offline with fakes and produces pending-review draft + audit
  events.
- Every safety rule has tests; injection tests pass.
- Retrieval metrics computed on dev; RAG vs LLM-only results only if actually run.
- Docs match implementation; no fabricated citations or metrics anywhere.
