# 04 - Technology Stack

## 1. How to Read This Document

Each technology entry states: purpose, working principle, alternatives, and the
reason for choosing it. "Declared" means present in `pyproject.toml` or requirements;
"implemented" means behavior exists in code and is verified. Declared dependencies
are not evidence of working integration.

## 2. Backend and Programming

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| Python 3.11 | Implementation language | Interpreted, batteries-included language with ML ecosystem | Java, TypeScript, C++ | Strongest ecosystem for ASR/NLP/embeddings/FAISS and fastest for a student team; repo CI uses 3.11 |
| FastAPI | HTTP API | ASGI framework; type hints generate validation and OpenAPI docs | Flask, Django REST | Native Pydantic integration, async, automatic docs, test client; less boilerplate than Django |
| Pydantic v2 | Data validation and schemas | Parses/coerces/validates typed models at runtime; JSON schema generation | dataclasses + manual checks, marshmallow | Used by FastAPI already; structured LLM output validation; clear error messages |
| Uvicorn | ASGI server | Runs the FastAPI app, handles HTTP lifecycle | Hypercorn, gunicorn+uvicorn workers | Standard local server for FastAPI; simple command |
| HTTPX | HTTP client | Sync/async HTTP client; used by frontend and LLM provider adapter | requests, urllib | Already declared; test client support; can be injected and mocked |

## 3. Speech Processing

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| faster-whisper | Bangla ASR | CTranslate2 reimplementation of Whisper; encoder-decoder transformer trained on multilingual speech; produces text with timestamps/language | OpenAI Whisper, hosted ASR APIs, Vosk | Faster on CPU, lower memory, pretrained multilingual model including Bengali; no training required |
| OpenAI Whisper (reference) | Original model and research reference | Pretrained multilingual sequence-to-sequence transformer | - | Used for documentation and algorithm understanding; faster-whisper is the runtime implementation |
| Audio preprocessing | Normalize input | Convert to mono, resample to 16 kHz, validate duration, optional loudness normalization | none | Match ASR expectations and reject bad uploads |
| Voice Activity Detection (VAD) | Optional | Detects speech segments to trim silence | Silero VAD via faster-whisper option | Improves short noisy clips; optional, not on critical path |

### Why not train Whisper from scratch?

- Whisper is already trained on large multilingual data including Bengali; a
  four-student AI Lab project has neither the dataset, GPU budget, nor time to match it.
- Fine-tuning would require labelled Bangla emergency audio, which we intentionally do
  not have (synthetic only), and would risk overstating clinical relevance.
- The research contribution is integration, extraction, retrieval, routing, safety and
  evaluation, not speech model training. We evaluate WER on our synthetic audio and
  document limitations such as accent, noise, and Banglish code-switching.

## 4. NLP and Information Extraction

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| Python regex/text normalization | Deterministic baseline extractor | Pattern matching on normalized Bangla/Banglish text; explicit rules for location/symptom/age cues | pure LLM only | Interpretable baseline for comparison, offline, zero cost; exposes LLM errors |
| LLM API (provider configurable) | Structured extraction and draft composition | Instruction + schema prompt to a hosted chat model; response parsed into Pydantic model | local open-weight model, no LLM | Better handling of varied phrasing; kept behind `LLMClient` interface so provider/model is configurable and mockable |
| Pydantic structured output | Validate extracted fields | Validate parsed JSON against `PatientFields`; reject missing/invalid/unknown enum values | JSON Schema only, manual parsing | Same schema across API, agent, tests; forces explicit null handling |

Provider selection is deliberately undecided in this document. `.env.example` defines
`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`. The team must choose and record a provider
before implementation; OpenAI API is one candidate, but the adapter boundary must not
depend on a specific vendor SDK. Offline tests always use a fake `LLMClient`.

## 5. Embeddings and RAG

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| Sentence Transformers | Embedding runtime | Loads transformer, mean-pools token embeddings, L2-normalizes | raw transformers, hosted embeddings | Simple stable API, local inference, works with multilingual-e5 |
| intfloat/multilingual-e5-base | Multilingual embedding model | Trained for multilingual retrieval; requires `query: ` / `passage: ` prefixes; 768-dim embeddings | LaBSE, mBERT, BM25 only | Supports Bangla and English in one vector space; good accuracy/size balance for local CPU |
| FAISS (CPU) | Vector index | Stores vectors and searches nearest neighbors (inner product on normalized vectors = cosine similarity) | NumPy brute force, Chroma, Milvus | Fast local search, simple index files, no server; NumPy acceptable for tiny corpus but FAISS is declared |
| Cosine similarity | Ranking signal | `cos(a,b) = (a·b)/(||a|| ||b||)`; on L2-normalized vectors equals dot product | Euclidean distance | Standard semantic similarity; normalized e5 outputs make dot product equivalent |
| Document chunking | Build retrievable units | Split documents into overlapping passages preserving headings and metadata | whole-document retrieval | Better top-K precision; sources map to readable excerpts |
| BM25 / reranking | Future enhancement | Lexical scoring / cross-encoder rerank | - | Optional improvement only if measured retrieval quality needs it; not initial scope |

## 6. Algorithms and Resources

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| Custom A* | Primary route search | Best-first search with priority `f(n)=g(n)+h(n)`; admissible heuristic keeps optimality | NetworkX only, BFS, Dijkstra only | Educational contribution; shows explored-node reduction; transparent implementation |
| Custom Dijkstra | Baseline route search | Uniform-cost search with priority `g(n)` | Bellman-Ford, Floyd-Warshall | Optimal baseline for non-negative weights; comparison target |
| `heapq` | Priority queue | Binary min-heap over tuples `(priority, tie_breaker, node)` | sorted lists, `queue.PriorityQueue` | Standard library, O(log V) push/pop, deterministic tie-breaking |
| Adjacency list | Graph representation | `dict[node, list[Edge(target, weight, street)]]` | adjacency matrix | Sparse road graph; O(V+E) memory; expandable attributes |
| NetworkX | Verification and comparison | Independent well-tested shortest-path implementation | hand-written only | Used only in tests/comparison to validate A*/Dijkstra results; not part of runtime path |
| Ambulance/hospital filtering | Resource selection | Deterministic predicates first, then rank by route cost | CSP solver, MILP | Explicit rules are sufficient; a full CSP solver is not implemented and must not be claimed |

## 7. Database and Storage

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| SQLite | Relational persistence | File-based SQL engine via Python `sqlite3`; transactions, foreign keys, indexes | PostgreSQL, MySQL, JSON files | Zero setup, local, sufficient for single-user simulation, standard library |
| JSON | Fixtures and evaluation artifacts | Structured interchange, human-readable | YAML, Parquet | Simple, schema-validatable, reviewable in Git |
| CSV | Synthetic resource tables | Tabular fixtures for ambulances/hospitals/scenarios | Excel, JSON | Already used in `visual-mvp/data/`; easy to inspect |
| FAISS index files | Vector store | Binary index saved to local path (ignored by Git) | DB vector extension | Fast local retrieval; rebuildable from corpus |
| Metadata + source references | Traceability | Chunk metadata stored as JSON alongside index | DB only | Enables citation display and retrieval evaluation |

## 8. Frontend and Visualization

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| Streamlit | Operator dashboard | Script reruns on interaction; session state; widgets; multipage navigation | React, Dash, Gradio | Fastest Python-only UI for six pages; team already uses it in visual-mvp |
| Pandas | Tabular data display/processing | DataFrame manipulation | Polars, plain dicts | Standard for synthetic data and evaluation tables |
| Plotly | Charts | Interactive JS charts from Python | Matplotlib, Altair | Interactivity and consistent look |
| Folium / PyDeck | Map visualization | Leaflet/Deck.gl map layers | Plotly maps | Used in visual-mvp via Folium; synthetic map overlay only |

## 9. Testing and Evaluation

| Technology | Purpose | Working principle | Alternatives | Why chosen |
|---|---|---|---|---|
| pytest | Test runner | Discovers `test_*.py`, fixtures, parametrization | unittest | Concise, widely used; already configured |
| scikit-learn | Classification metrics | precision/recall/F1 and confusion matrices | manual formulas | Trusted implementations; compare with manual tests |
| JiWER | WER | Normalizes text, aligns reference/hypothesis, computes edit operations | manual Levenshtein | Standard ASR metric tool |
| NumPy | Numerics | Arrays, vector math, percentiles | pure Python | Needed for embeddings and metrics |
| Pandas | Result aggregation | Tables, grouping, summaries | pure Python | Evaluation reports and dashboard |

## 10. Development Tools

VS Code, Git, GitHub, Python `venv`, `.env` configuration (python-dotenv or
pydantic-settings), Ruff, MyPy, pre-commit, GitHub Actions CI.

## 11. Deliberately Excluded Technologies

| Technology | Why excluded initially | Revisit only if |
|---|---|---|
| React / Next.js | Adds JS toolchain and duplicated validation for an operator dashboard with six internal pages; Streamlit is sufficient | A real deployment requires custom UX, auth, or many concurrent users |
| PostgreSQL | Single-user local simulation; SQLite has SQL, constraints, foreign keys, transactions | Multiple concurrent writers, remote deployment, or dataset size beyond SQLite comfort |
| Docker | Adds build/runtime complexity without solving an academic requirement; local venv works on Windows | Reproducible multi-service deployment is required by supervisor or evaluation |
| Kubernetes / microservices | Massive operational overhead for one local API process; hurts our ability to test offline | Never for this AI Lab project scope |
| Celery/Redis/queues | No background job requirement; requests are short-lived in simulation | Long ASR jobs require async job queue |
| LangChain/LlamaIndex | Frameworks hide core RAG/agent mechanics we must explain in viva | Team has measured a benefit after core implementation |
| Real map/GPS APIs | Out of scope; would imply live data | A verified synthetic map layer is chosen and documented |

## 12. Version Pinning Policy

- `pyproject.toml` and `requirements.txt` declare minimum versions; CI installs from
  them with Python 3.11.
- Record exact versions (`pip freeze`) in the evaluation report for measured runs.
- Model identifiers (`WHISPER_MODEL_SIZE`, `EMBEDDING_MODEL`) are configuration, not
  hardcoded.
