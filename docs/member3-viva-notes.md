# Member 3 Viva Notes (Beginner-Friendly Guide)

> **Important scope reminder:** This project is a **university academic simulation**
> (United International University AI Lab). It is **never** for real emergencies,
> medical diagnosis, treatment advice, or real patient data.

---

## 1. What Member 3 Owns (In Plain English)

Imagine an emergency call center training simulator. Four teammates build four
parts:

- **Member 1** builds the database, API server, and shared data shapes (`core/`).
- **Member 2** turns audio into text (speech-to-text) and pulls out patient details
  (NLP extraction + LLM client).
- **Member 4** calculates road routes (A* and Dijkstra), filters ambulances and
  hospitals, and builds the web dashboard.
- **Member 3 (You)** builds **four connected pieces**:
  1. **The Library Search (`rag/`):** reads reference protocol documents, chops them
     into small searchable pieces ("chunks"), turns text into numbers ("vectors"),
     and finds the most relevant chunks for a case.
  2. **The Checklist Runner (`agent/`):** runs every step of the pipeline in a fixed,
     safe order using a strict allowlist of tools, and writes a clear summary for the
     human operator.
  3. **The Safety Brakes (`safety/`):** checks 21 deterministic safety rules
     (`SR-01` to `SR-21`), makes sure missing information never lowers urgency,
     blocks unapproved free text, and makes sure nothing bypasses human review or
     audit logging.
  4. **The Scorecard & Experiment (`evaluation/`):** measures retrieval quality,
     tool accuracy, safety violations, audit completeness, and compares **RAG-assisted**
     vs **LLM-only** explanations in an isolated offline experiment.

---

## 2. What Each Member 3 File Does

### Protocol Data & Dev Labels (`data/protocols/`)

| File | What it does | Current status |
|---|---|---|
| `data/protocols/*.md` (6 files) | Short original synthetic educational guides: chest pain, breathing difficulty, road accident, unconscious patient, burn, and general emergency workflow. | All 6 are `approval_status="draft"` — **still need team/supervisor human review**. |
| `data/protocols/provenance.json` | Metadata table listing each protocol's `doc_id`, title, author note, `source_url: null`, `approval_status: "draft"`, and exact LF raw-byte SHA-256 checksum. | Checked automatically when loading protocols. |
| `data/protocols/retrieval_eval_queries.jsonl` | 36 synthetic development queries (32 in-scope Bangla/Banglish/mixed + 4 out-of-scope like weather/cricket) used to test retrieval. | All 36 are `pending_second_member_review`. |
| `data/protocols/rag_vs_llm_dev_tasks.jsonl` | 15 synthetic development-only tasks (`split="dev"`) used for Experiment 1 (RAG vs LLM-only). | All 15 are `pending_second_member_review`. |

### RAG / Protocol Retrieval (`src/triage/rag/` & `scripts/build_index.py`)

| File | What it does (in simple words) |
|---|---|
| `src/triage/rag/chunker.py` | Loads protocols from `provenance.json` (by default only `approved` docs; dev code must pass `include_drafts=True`), verifies SHA-256 checksums, splits Markdown by headings into ~700-character chunks with ~100-character **whole-word** overlap (never cutting English or Bangla words in half), and gives each chunk a stable ID like `chest_pain_reference::c0001`. |
| `src/triage/rag/embedder.py` | Converts text into L2-normalized float32 vectors. `E5Embedder` wraps `intfloat/multilingual-e5-base` and adds `"query: "` before queries and `"passage: "` before chunks. `HashFakeEmbedder` creates deterministic fake vectors offline so CI tests run with zero internet or downloads. Also provides `cosine_similarity(a, b)`. |
| `src/triage/rag/faiss_store.py` | Stores passage vectors in a FAISS `IndexFlatIP` (exact inner product = cosine similarity on normalized vectors), keeps chunk metadata aligned with row numbers, saves/loads `data/index/` (which is gitignored), and rejects dimension mismatches or empty-index crashes. |
| `src/triage/rag/retriever.py` | `FAISSRetriever` validates `query` and `1 <= top_k <= 10`, embeds the query, searches FAISS, returns ranked `RetrievedChunk` objects (or `[]` on empty index). Defaults to `min_similarity=None` (plain top-K cosine similarity) because a single cosine threshold does not reliably separate out-of-scope queries on this small corpus. Also has `build_retrieval_query` and `validate_citations`. |
| `scripts/build_index.py` | Command-line tool that reads protocols, chunks them, embeds them, and saves `protocols.faiss`, `chunk_ids.json`, `chunks.json`, and `meta.json` into `data/index/`. Refuses draft protocols unless `--include-drafts` is passed explicitly. |

### Agent & Allowlisted Tools (`src/triage/agent/`)

| File | What it does (in simple words) |
|---|---|
| `src/triage/agent/schemas.py` | Defines the 8 allowlisted tool names (`ToolName`), strict Pydantic input/output models (`extra="forbid"`), `ToolCall`, `ToolResult`, `LLMExplanation`, and structural Python `Protocol` interfaces so we can plug in fakes for Member 1/2/4 during offline tests. |
| `src/triage/agent/prompts.py` | Holds the composition prompt constants and `sanitize_untrusted_text` / `sanitize_untrusted_payload`, which neutralize delimiter tokens (`<<<`, `>>>`, `UNTRUSTED_CASE_DATA_JSON`) so caller text cannot escape the untrusted-data box. Used **only** inside Experiment 1, never in the product draft summary. |
| `src/triage/agent/tools.py` | `ToolRegistry` runs only allowlisted tools. It safely handles malformed arguments (`list`, `str`, `int`, `None`), dumps and **re-validates** existing Pydantic models (blocking `model_construct` bypasses) on both inputs and outputs, catches timeouts/exceptions into typed `ToolResult` errors, and writes redacted error events via `GuardedAuditRepository` (failing closed if audit writing fails). |
| `src/triage/agent/orchestrator.py` | `TriageOrchestrator` (implements `core.protocols.Orchestrator`) runs the exact pipeline in Python (`process` and `recompute`), never letting an LLM pick tools or decide facts. **LLM free text is completely disabled** here—summaries are always built by `compose_template_summary`. Always ends in `CaseStatus.PENDING_REVIEW` with `requires_human_review=True`. |

### Safety Rules, Escalation & Review (`src/triage/safety/`)

| File | What it does (in simple words) |
|---|---|
| `src/triage/safety/rules.py` | Implements deterministic predicates for `SR-01`–`SR-16` and `SR-21`, the closed canonical allowlists `ALLOWED_SYMPTOM_CODES` (14 codes from `docs/10_NLP_EXTRACTION.md`) and `ALLOWED_FLAG_CODES`, `load_graph_node_ids()` (reads the 36 known nodes from `data/graph/nodes.csv`), `derive_required_facilities`, `compose_template_summary`, and `DeterministicSafetyValidator`. Missing verification context (`valid_graph_node_ids`, `tool_ambulance`, `tool_hospitals`, `retrieved_chunks`) fails closed (`blocked=True`) **when the corresponding field is present in the draft and needs verifying**; `SR-01` is skipped inside `_evaluate_all` when `context is None` (direct 3-arg `validate()` calls), whereas `TriageOrchestrator` always supplies a `SafetyContext` (see Q12). |
| `src/triage/safety/escalation.py` | Implements `EscalationPriority` (`standard_review` < `elevated_review` < `urgent_review` — strictly a review-queue priority, **not** a clinical triage score) and `evaluate_escalation`. Mathematically monotonic: missing fields, uncertain statements, or unrecognized text can only keep or **raise** priority, never lower it. |
| `src/triage/safety/review.py` | Implements `SR-17`–`SR-20`: state-machine checks (`validate_case_transition`, `validate_review_decision`), `redact_audit_payload` (redacts `raw_text`, `transcript`, `source_text`, prompts, audio, stack traces, and secrets), `check_sr19_audit_completeness`, `check_sr20_audit_append_only`, and two injectable wrappers (`GuardedAuditRepository`, `GuardedReviewRepository`) matching Member 1's repository interfaces. |

### Evaluation Metrics & Experiment 1 (`src/triage/evaluation/`)

| File | What it does (in simple words) |
|---|---|
| `src/triage/evaluation/retrieval_metrics.py` | Computes Precision@K, Recall@K, MRR, source attribution correctness, and reports out-of-scope queries separately with their real similarity scores. |
| `src/triage/evaluation/agent_metrics.py` | Computes order-preserving tool-call accuracy (reversed calls cannot score `1.0`), invalid tool-call rate, tool-failure handling rate, safety violations by rule & case ID, audit completeness rate, human review gate counts, linear-interpolated latency percentiles (p50/p95), and dual-rater Cohen's kappa. |
| `src/triage/evaluation/rag_vs_llm_experiment.py` | Controlled Experiment 1 harness comparing Condition A (`llm_only`, `sources=[]`) vs Condition B (`rag_assisted`, top-K `FAISSRetriever` chunks) on dev data only (`split="dev"`). Reads `.env` safely via `Settings()`, never prints keys, rejects `used_real_model=True` for fake/missing clients, and outputs `NOT_RUN` when no real LLM adapter/key is ready. |

### Member 3 Offline Tests (96 tests total; 280 across whole repo)

- `tests/unit/test_rag.py` (11 tests): chunker determinism, whole-word Bangla/English overlap, provenance checksums, E5 prefixes, cosine similarity, FAISS round-trip, empty index, optional threshold.
- `tests/evaluation/test_retrieval_metrics.py` (6 tests): hand-calculated P@K, R@K, MRR, attribution, separate out-of-scope score reporting.
- `tests/unit/test_agent.py` (25 tests): `Orchestrator` protocol, audio/text order, missing location, no eligible resources, malformed args, `model_construct` re-validation, injected LLM having zero effect, delimiter neutralization, unconditional human review.
- `tests/unit/test_safety.py` (36 tests): positive & negative tests for every rule `SR-01`..`SR-21`, missing-data monotonicity sweep, property sweep over hospital eligibility, fail-closed missing-context blocks, closed symptom/flag sets, EN/BN/Banglish negation & unrecognized statements forcing escalation.
- `tests/integration/test_audit_integration.py` (9 tests): real `TriageOrchestrator` + `DeterministicSafetyValidator` + `FAISSRetriever` running against Member 1's real SQLite repositories (`tmp_path`), `GuardedAuditRepository`, `GuardedReviewRepository`, per-append audit failure tests (1st through final `recommendation_created` on both text and audio cases), audit exception-type propagation (`TriageError` vs `ServiceUnavailableError`), and blocking/filtering unknown symptoms & nodes from summaries.
- `tests/evaluation/test_agent_metrics.py` (9 tests): hand-calculated metrics including reversed tool calls, dev-only split guard, zero secret leakage, `NOT_RUN`, `used_real_model=True` rejection on fakes, controlled fake dry-run, and product pipeline isolation.

---

## 3. How Data Flows Through Member 3's Code

```mermaid
flowchart TD
    A["1. CaseRecord arrives (text or audio)"] --> B["Emit case_received audit event"]
    B --> C{"Input is audio?"}
    C -- Yes --> D["Tool: transcribe_audio -> emit asr_completed"]
    C -- No --> E["Tool: extract_fields -> emit fields_extracted"]
    D --> E
    E --> F["Tool: retrieve_protocols (FAISSRetriever) -> emit protocols_retrieved"]
    F --> G{"location_node_id in known graph nodes?"}
    G -- No --> H["Skip routing, flag missing_location"]
    G -- Yes --> I["Tool: find_available_ambulances & recommend_hospitals -> emit resources_filtered, route_computed"]
    H --> J["Compose draft with compose_template_summary (NO LLM free text)"]
    I --> J
    J --> K["Tool: validate_safety (DeterministicSafetyValidator SR-01..SR-16, SR-21)"]
    K --> L["Re-compose safe summary with fixed template (none/blocked lines for blocked sections)"]
    L --> M["Emit safety_validated & recommendation_created, then save pending_review recommendation"]
    M --> N["Return OrchestrationResult (status=pending_review, requires_human_review=True)"]
```

**Simple illustrative walkthrough of one example (using an injected/fake extractor — Member 2's `src/triage/nlp/` is still a placeholder):**
1. A case arrives with Bangla text `"মিরপুর ১০ থেকে বুকে ব্যথা, রোগী সচেতন, বয়স ৫৫ বছর।"` (`case_received` is logged with a `correlation_id`).
2. `ToolRegistry` validates the input and calls the injected `extract_fields` adapter -> in this example, it returns `PatientFields(location_node_id="mirpur_10", reported_symptoms=["chest_pain"], age_years=55, consciousness="conscious", breathing="unknown")` (note that breathing is NOT stated in the text, so it stays `"unknown"` rather than being guessed).
3. `build_retrieval_query` turns those fields into a clean query string; `FAISSRetriever` embeds it with `"query: "` and fetches the top-K matching chunks from `data/protocols/` (e.g., `chest_pain_reference::c0001`).
4. Because `"mirpur_10"` is in `valid_graph_node_ids` (loaded from `data/graph/nodes.csv`), `derive_required_facilities` deterministically chooses `{"er_basic", "cardiac_care"}` (never decided by an LLM), and the ambulance and hospital tools run.
5. `compose_template_summary` formats the exact draft summary from those validated tool objects and citations—never calling an LLM for free text.
6. `DeterministicSafetyValidator` checks `SR-01`..`SR-16` and `SR-21` using the exact tool outputs, `retrieved_chunks`, and `valid_graph_node_ids`. If anything is tampered with or missing verification context, `blocked=True`.
7. `evaluate_escalation` computes review-queue priority (making sure missing/uncertain/unrecognized data never lowers priority).
8. Every audit event goes through `GuardedAuditRepository` (redacting `raw_text`, `transcript`, `source_text`, prompts, and secrets, and failing closed if writing fails).
9. The orchestrator emits `recommendation_created` **before** saving the recommendation and updating the case status to `pending_review` (so a failed final audit append never leaves an unaudited recommendation), and returns `OrchestrationResult(status=CaseStatus.PENDING_REVIEW)`—it can **never** approve a case by itself. (True single-transaction atomicity across audit, recommendation, and case tables still requires a combined transactional method in Member 1's `src/triage/storage/repository.py`.)

---

## 4. Why Each Design Choice Was Made (And Honest Limitations)

1. **Why Python controls the pipeline instead of letting an LLM choose tools:**
   If an LLM decided which tools to run, a prompt injection or model mistake could skip `validate_safety` or invent a hospital. Hardcoding the sequence in Python makes the order testable, auditable, and impossible to bypass.
2. **Why LLM free text is disabled in the product pipeline:**
   Free-form text in English, Bangla, and Banglish cannot be 100% reliably verified with keyword blocklists against clinical diagnosis, dosing advice, fabricated resource IDs, or "review not required" text. Using `compose_template_summary` + closed canonical code sets (`ALLOWED_SYMPTOM_CODES`, `ALLOWED_FLAG_CODES`) guarantees zero hallucinated prose in operator summaries.
3. **Why `ToolRegistry` dumps and re-validates Pydantic models:**
   In Pydantic v2, `Model.model_construct(...)` creates an object *without* running validators. Dumping the object (plus extra attributes) and running `model_validate` catches invalid instances before any tool runs.
4. **Why `FAISSRetriever` has `min_similarity=None` by default:**
   On this small 6-document corpus (34 chunks, 36 dev queries), a single cosine
   threshold does not reliably separate in-scope from out-of-scope queries. With
   the offline `HashFakeEmbedder(dim=128)` (measured 2026-12-27), in-scope top-1
   scores are `0.106–0.596` and out-of-scope top-1 scores are `0.173–0.226`, which
   directly overlap. Real `intfloat/multilingual-e5-base` scores are **unmeasured**
   in this offline environment (attempted 2026-12-27; weights are not cached
   locally and no network is available). Therefore we return plain top-K cosine
   similarity by default and report out-of-scope scores separately.
5. **Why SR-06 is marked `PARTIAL`:**
   Structured field contradictions (e.g., `breathing=normal` with `breathing_difficulty`) are caught deterministically, and we added clause-level negation handling in English, Bangla, and Banglish. However, synonym-based free-text conflict detection is inherently incomplete (it cannot catch every idiom, slang, or multi-sentence coreference). To fail safely, any unrecognized or uncertain statement emits `unparsed_statement` / `uncertain_statement` and forces escalation without lowering priority.
6. **Why SR-17 and SR-19 are not enforced end-to-end yet:**
   Member 3 built `GuardedAuditRepository` (wired inside `TriageOrchestrator` and
   `ToolRegistry`) and `GuardedReviewRepository` (provided for injection and
   verified in integration tests, but **not** wired into `TriageOrchestrator`,
   `ToolRegistry`, `EmergencyService`, or the default FastAPI review routes).
   Member 1 owns `src/triage/storage/` and `src/triage/api/`: direct calls to
   `SQLiteReviewRepository.record_decision` (`src/triage/storage/repository.py`),
   `append_audit_event` (`src/triage/storage/audit.py`), and
   `EmergencyService._record_failure` (`src/triage/api/services.py`) still bypass
   Member 3's helpers until Member 1 wires them in.
7. **Why real-model Experiment 1 results are `NOT RUN`:**
   Member 2's `src/triage/llm/` provider adapter is still a placeholder and `.env` has no API key configured. Rather than inventing numbers, the harness runs offline tests with `FakeExperimentLLMClient` (`FAKE_DRY_RUN`), blocks `used_real_model=True` for fake or missing clients, and explicitly reports `NOT_RUN` for real-model results.
8. **Why protocols and dev labels still need human review:**
   All 6 Markdown protocols in `data/protocols/` are team-written academic drafts (`approval_status="draft"`, `source_url=null`), and all 36 retrieval dev queries plus 15 Experiment 1 dev tasks are marked `pending_second_member_review` (and human rubric scores are `pending_human_scoring`).

---

## 5. 20 Likely Viva Questions and Clear Answers

### Q1. What is an embedding, and why do we use `intfloat/multilingual-e5-base`?
An embedding is a list of numbers (a vector, 768 floats for E5-base) that represents the meaning of a sentence so that similar meanings point in similar directions. We chose `intfloat/multilingual-e5-base` because our synthetic emergency reports mix Bangla, Banglish, and English, and E5-base supports multilingual retrieval natively.

### Q2. Why must we add `"query: "` and `"passage: "` prefixes for E5?
The E5 model was trained asymmetrically: short search queries always began with `"query: "` and longer reference passages always began with `"passage: "`. Skipping those prefixes shifts the vectors into the wrong subspace and degrades ranking quality.

### Q3. Why does FAISS `IndexFlatIP` give cosine similarity?
Cosine similarity is `(a · b) / (||a|| * ||b||)`. Because `E5Embedder` and `HashFakeEmbedder` L2-normalize every vector to length `1.0` (`||a|| = ||b|| = 1`), the denominator becomes `1`, so exact inner product (`IndexFlatIP`) equals exact cosine similarity.

### Q4. Why did you use heading-aware chunking with whole-word overlap?
Emergency protocols have headings like "Intake Checklist" and "Escalation". Splitting by headings keeps each section's context (`section_path`) together. Overlapping ~100 characters between consecutive chunks preserves sentences near chunk boundaries, and snapping to whole words ensures Bangla and English words are never sliced mid-word.

### Q5. Why don't you filter out-of-scope queries with a fixed cosine similarity threshold?
On this small 6-document corpus (34 chunks), measured offline `HashFakeEmbedder(dim=128)` top-1 scores (2026-12-27) overlap directly: in-scope queries score `0.106–0.596` while out-of-scope queries score `0.173–0.226`, so a fixed threshold drops real Bangla queries. Real `intfloat/multilingual-e5-base` out-of-scope score ranges are **unmeasured** (attempted 2026-12-27 offline without cached weights). Therefore `FAISSRetriever` keeps `min_similarity=None` by default (optional setting) and `evaluate_retrieval` reports out-of-scope scores separately.

### Q6. Why does `load_protocol_corpus` reject draft protocols by default?
In a safety-critical design, unreviewed documents should never enter the retrieval index silently. `load_protocol_corpus` defaults to `include_drafts=False` (only `approval_status == "approved"`), so developers must pass `include_drafts=True` (or `--include-drafts`) explicitly while all 6 protocols are still awaiting team/supervisor sign-off.

### Q7. How do you test RAG and the agent offline without downloading models or calling APIs?
We use dependency injection: `FAISSRetriever` takes any `Embedder` (`HashFakeEmbedder` in CI), and `TriageOrchestrator` takes protocol interfaces for ASR, extractor, ambulance service, hospital service, safety validator, and storage. All 280 tests run offline with zero network calls.

### Q8. Why is orchestration control flow written in Python instead of an autonomous LLM tool-calling loop?
A fixed Python sequence guarantees that extraction, retrieval, deterministic resource filtering, safety validation, and audit logging always run in the exact order required by `docs/INTERFACE_AGREEMENT.md` §6. An LLM can never skip safety checks or invent an unlisted tool.

### Q9. What happens if someone passes a non-allowlisted tool name or malformed arguments to `ToolRegistry.run`?
`ToolRegistry` checks `ToolName` (8 allowlisted tools only). Unknown names return `ToolResult(ok=False, error_code="invalid_tool_call")`. Malformed argument types (`list`, `str`, `int`, `None`, wrong Pydantic model) return `ToolResult(ok=False, error_code="invalid_tool_args")` with a redacted audit event (`arg_keys` and `arg_type` only) and never raise an uncaught exception.

### Q10. What is a Pydantic `model_construct` bypass, and how does `ToolRegistry` block it?
`SomeModel.model_construct(...)` builds a Pydantic object without running field validators, so someone could pass an empty text string or `requires_human_review=False`. `ToolRegistry.run` never trusts an existing `BaseModel` instance—it dumps all fields (plus any extra attributes) and re-runs `model_validate` on both inputs and outputs before/after calling the tool.

### Q11. Why did you disable LLM-written free text in `TriageOrchestrator`?
In independent testing, free-form LLM text could still slip past keyword blocklists with paraphrased diagnoses, treatment advice, fabricated resource IDs, or "review not required" statements across languages. Disabling LLM free text completely in the product pipeline and building summaries solely with `compose_template_summary` eliminates that entire failure class.

### Q12. How do SR-08 and SR-10 work without relying on keyword blocklists, and what are the limits of fail-closed context checking?
Instead of searching free text for bad words, SR-08 and SR-10 enforce closed sets and exact structural matching: `reported_symptoms` must come from the 14-code `ALLOWED_SYMPTOM_CODES`, `flags` from `ALLOWED_FLAG_CODES`, `location_node_id` from known graph nodes (`data/graph/nodes.csv`), ambulance/hospital fields must equal tool results verbatim, citations must match `retrieved_chunks` verbatim (including `text`), and `summary` must match `compose_template_summary` verbatim.

Two important qualifications apply to the fail-closed claim:
1. **Missing verification context blocks only when a corresponding field is present and needs verifying:** missing `valid_graph_node_ids` blocks when `location_node_id` is not `None`, missing `tool_ambulance` blocks when `draft.ambulance` is not `None`, missing `tool_hospitals` blocks when `draft.hospitals` is not `None`, and missing `retrieved_chunks` blocks when `draft.sources` is non-empty. A minimal draft with `location_node_id=None`, `ambulance=None`, `hospitals=None`, and `sources=[]` does not block for missing context because nothing needs external verification.
2. **`SR-01` is skipped when `context is None`:** in `DeterministicSafetyValidator._evaluate_all`, `check_sr01_input_limits` runs only when `context is not None` (so direct 3-argument `validate()` calls skip `SR-01`). On the real `TriageOrchestrator` path with the default `DeterministicSafetyValidator`, `TriageOrchestrator` always passes `retrieved_chunks` and `valid_graph_node_ids`, so `make_validate_safety_tool` always builds a `SafetyContext` and `SR-01` **does** run for `source_text` (when non-`None`) and `asr_duration_sec` (when non-`None` during `process()`). However, there are still real caveats on that path: raw audio byte-size/MIME/extension checks happen in Member 1's `EmergencyService.submit_audio` (not in `TriageOrchestrator`), a text case with `raw_text=None` skips the `SR-01` text check (caught instead by `extraction_empty_input` + `URGENT_REVIEW`), `recompute()` does not re-pass `asr_duration_sec`, and `make_validate_safety_tool` constructs `SafetyContext` with default `max_audio_seconds=120`, which overrides a custom `max_audio_seconds` passed to `TriageOrchestrator`.

### Q13. How do you guarantee unknown values never appear in a summary?
`compose_template_summary` always prints all 8 fixed template lines—it does **not** omit blocked sections—and substitutes safe placeholders or filters values instead:
- `location_node_id` is shown only if it is in `valid_graph_node_ids`; otherwise it prints `location=unverified`, `location=unmapped` (if only `location_text` was given—raw caller `location_text` is never echoed), or `location=unknown`.
- `reported_symptoms` are filtered strictly to `ALLOWED_SYMPTOM_CODES` (printing `symptoms=none` if none remain), and `flags` are filtered strictly to `ALLOWED_FLAG_CODES` (printing `Flags: none` if none remain).
- For ambulance, hospital, and citation lines, instead of dropping the line, it prints an explicit `"none"` or `"blocked"` line:
  - `Simulated ambulance: blocked (unverified tool result)` when `ambulance != tool_ambulance`, or `Simulated ambulance: none (location node unavailable)` when `ambulance is None` (including after `TriageOrchestrator` clears a blocked ambulance).
  - `Hospital ranking: blocked (unverified tool result)` when `hospitals != tool_hospitals`, or `Hospital ranking: none (location node unavailable)` when `hospitals is None`.
  - `Protocol sources: blocked (unverified citations)` when `sources` do not match `retrieved_chunks`, or `Protocol sources: none` when `sources` is empty.

### Q14. Why is SR-06 marked `PARTIAL` instead of `COMPLETE`?
SR-06 catches structured contradictions deterministically (such as `breathing=normal` combined with `breathing_difficulty`, or cross-source disagreements) and handles clause-level negation in English, Bangla, and Banglish. However, synonym/rule-based free-text conflict detection cannot cover every possible idiom or phrasing in natural speech, so calling it `COMPLETE` would be dishonest. Any unrecognized or uncertain statement emits `unparsed_statement` or `uncertain_statement` and forces human escalation.

### Q15. How do you prove that "missing data never lowers urgency"?
In `src/triage/safety/escalation.py`, missing safety-critical fields (`location`, `reported_symptoms`, `consciousness=unknown`, `breathing=unknown`) escalate conservatively to `URGENT_REVIEW`, missing `age_years` escalates to at least `ELEVATED_REVIEW`, and missing confidence escalates to at least `ELEVATED_REVIEW` **when a `confidence_threshold` is configured** (default is `None`). `test_missing_data_never_lowers_escalation_urgency` exhaustively tests masking all non-empty subsets of fields across multiple base cases (with `confidence_threshold=None` and `0.7`) and asserts `priority_rank(masked) >= priority_rank(full)`.

### Q16. How do you protect against prompt injection in caller text or retrieved protocol documents?
Three layers: (1) Python controls the workflow and never lets text trigger approvals or tool calls; (2) `prompts.py` neutralizes delimiter sequences (`<<<`, `>>>`, `UNTRUSTED_CASE_DATA_JSON`) before wrapping untrusted data; (3) `TriageOrchestrator` disables LLM free text in product summaries, and SR-09 flags suspicious injection patterns for audit while blocking any tampered summary directive.

### Q17. Why are SR-17 and SR-19 marked `NOT COMPLETE` end-to-end?
Member 3 implemented `validate_review_decision`, `redact_audit_payload`, `GuardedReviewRepository`, and `GuardedAuditRepository`. `GuardedAuditRepository` is wired inside `TriageOrchestrator` and `ToolRegistry`, whereas `GuardedReviewRepository` is provided for injection and tested in integration tests (not wired into the default API review routes). Member 1's `SQLiteReviewRepository.record_decision` (`src/triage/storage/repository.py`) does not yet reject automated reviewer IDs like `"agent"`, `append_audit_event` (`src/triage/storage/audit.py`) does not yet call `redact_audit_payload`, and `EmergencyService._record_failure` (`src/triage/api/services.py`) swallows audit write errors. Because Member 3 does not edit Member 1's files, SR-17 and SR-19 remain `NOT COMPLETE` until Member 1 applies those exact changes.

### Q18. What happens if writing to the audit log fails during orchestration or a tool error?
Both `GuardedAuditRepository.append` and `ToolRegistry._record_audit_error` fail closed: any `TriageError` subclass raised by the underlying audit store (such as `ConflictError`, `NotFoundError`, or `TriageValidationError`) propagates unchanged, while any other unexpected exception (such as `RuntimeError` or `sqlite3.Error`) is wrapped in `ServiceUnavailableError`. `TriageOrchestrator` emits `asr_completed`, `fields_extracted`, and `recommendation_created` **before** persisting the corresponding case or recommendation update, so failing any audit append—including the final `recommendation_created` append—aborts immediately and never persists an unaudited recommendation or `pending_review` transition (tested in `test_every_audit_append_failure_leaves_no_unaudited_recommendation_text` and `test_every_audit_append_failure_leaves_no_unaudited_recommendation_audio`). **Limitation:** because Member 1's SQLite repositories each commit their own separate transactions, true single-transaction atomicity (preventing an orphan `recommendation_created` event if `recommendations.save` fails afterward) requires a combined transactional method in Member 1's `src/triage/storage/repository.py`.

### Q19. How does Experiment 1 (RAG-assisted vs LLM-only) avoid unfair comparison or data leakage?
Both Condition A (`llm_only`, `sources=[]`) and Condition B (`rag_assisted`, top-K `FAISSRetriever` chunks) run on the exact same 15 **development-only** tasks (`split="dev"` enforced; held-out `test` split is rejected by default), with identical `PatientFields`, identical controlled tool outputs, and the same LLM client. Real-model results are currently `NOT RUN` (awaiting Member 2's `src/triage/llm/` adapter and a local `.env` API key), and `run_rag_vs_llm_experiment` raises `TriageValidationError` if anyone tries to pass `used_real_model=True` with a fake or missing client.

### Q20. How is `compute_tool_call_accuracy` calculated, and why do reversed calls not score `1.0`?
`compute_tool_call_accuracy` uses a monotonic cursor (`order-preserving subsequence matching`) to check expected tool calls against successful actual tool calls. If expected order is `[extract_fields, retrieve_protocols]` and actual order is reversed `[retrieve_protocols, extract_fields]`, only one call can match in order (`1/2 = 0.5`), enforcing the orchestration order contract in `docs/INTERFACE_AGREEMENT.md` §6.
