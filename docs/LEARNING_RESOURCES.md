# Learning Resources

Official documentation and study order for each member. Read a resource in the
phase where its concept is first needed; do not front-load everything.

## 1. Shared Core Resources

| Topic | Link |
|---|---|
| Python tutorial | https://docs.python.org/3/tutorial/ |
| Git documentation | https://git-scm.com/doc |
| FastAPI tutorial | https://fastapi.tiangolo.com/tutorial/ |
| Pydantic docs | https://docs.pydantic.dev/latest/ |
| Streamlit docs | https://docs.streamlit.io/ |
| faster-whisper | https://github.com/SYSTRAN/faster-whisper |
| OpenAI Whisper | https://github.com/openai/whisper |
| Sentence Transformers | https://sbert.net/ |
| multilingual-e5-base | https://huggingface.co/intfloat/multilingual-e5-base |
| FAISS | https://faiss.ai/ |
| NetworkX | https://networkx.org/documentation/stable/ |
| SQLite docs | https://www.sqlite.org/docs.html |
| Pandas docs | https://pandas.pydata.org/docs/ |
| NumPy docs | https://numpy.org/doc/ |
| Plotly Python | https://plotly.com/python/ |
| pytest docs | https://docs.pytest.org/en/stable/ |
| JiWER | https://github.com/jitsi/jiwer |
| OpenAI API docs | https://platform.openai.com/docs/ |
| A* introduction (Red Blob Games) | https://www.redblobgames.com/pathfinding/a-star/introduction.html |
| scikit-learn metrics | https://scikit-learn.org/stable/modules/model_evaluation.html |
| Hugging Face RAG cookbook (optional) | https://huggingface.co/learn/cookbook/rag_zephyr_langchain |
| Mermaid docs | https://mermaid.js.org/intro/ |

Provider note: the project keeps the LLM provider configurable through an interface.
Read the OpenAI docs only as a candidate provider reference; do not couple domain
code to a vendor SDK.

## 2. Member 1 - Backend, DB, Architecture

**Order:**

1. Python tutorial (modules, classes, exceptions, typing, files).
2. Git doc (branching, merging).
3. Pydantic docs (models, validators, settings).
4. FastAPI tutorial (params, dependencies, errors, testing, bigger apps).
5. SQLite docs + SQL tutorial (schema, constraints, transactions, indexes).
6. pytest docs (fixtures, tmp_path, parametrize).
7. Mermaid docs for ERD/sequence/flow diagrams.
8. HTTP/REST refresher (methods/status codes) - FastAPI tutorial covers most.

**Practice:** build a toy Pydantic model + FastAPI route + SQLite insert + test with
`tmp_path` before touching project code.

## 3. Member 2 - ASR and NLP

**Order:**

1. Python tutorial (functions, data structures, regex, typing).
2. Pydantic docs (models, validators, JSON schema).
3. OpenAI Whisper repo README (model sizes, multilingual behavior, limitations).
4. faster-whisper README (API, compute types, VAD, word timestamps).
5. JiWER README (WER, normalization, `process_words`).
6. scikit-learn precision/recall/F1 docs.
7. OpenAI API structured outputs/function calling docs (if provider selected; learn
   JSON schema/validation concepts regardless).
8. NumPy docs (arrays, dtype, normalization).

**Practice:** hand-compute WER and P/R/F1 on small examples; run faster-whisper on a
short synthetic clip (optional local) and inspect segments.

## 4. Member 3 - RAG, Agent, Safety

**Order:**

1. Python tutorial + Pydantic docs (schemas, `extra="forbid"`).
2. Sentence Transformers docs (encode, normalize, similarity).
3. multilingual-e5 model card (`query:`/`passage:` prefixes, max length).
4. FAISS wiki/docs (`IndexFlatIP`, `add`, `search`, `save`, `read_index`).
5. NumPy docs (normalization, dot product).
6. OpenAI API docs for function calling/structured outputs concepts (provider-neutral
   design).
7. Red Blob/OWASP-style prompt injection reading and general guardrail concepts;
   instructor/supervisor guidance on human-in-the-loop.
8. pytest docs for invariant tests and fixtures.

**Practice:** build a tiny in-memory FAISS index over 5 synthetic passages with fake
vectors, verify top-K and metadata mapping before using the real model.

## 5. Member 4 - Algorithms, UI, Evaluation

**Order:**

1. Python tutorial (`heapq`, classes, dataclasses, `time`).
2. Red Blob Games A* introduction (frontier, g/h/f, heuristic).
3. NetworkX shortest path docs (for verification) + graph concepts.
4. NumPy docs (percentiles) + Pandas docs (CSV load/validation).
5. Streamlit docs (forms, session state, multipage navigation, file upload, caching).
6. Plotly Python docs (bar/line/scatter charts).
7. FastAPI tutorial (only the testing/client basics for UI integration).
8. pytest docs (parametrize, fixtures, approx).

**Practice:** implement Dijkstra/A* on a 5-node graph by hand and in Python; compare
with NetworkX; trace `f = g + h` on paper.

## 6. Suggested Weekly Study Map

| Week | All members | Focus |
|---|---|---|
| 1 | Python, Git, requirements/architecture docs | Contracts agreement |
| 2 | Pydantic + module-specific basics | Environment + contracts |
| 3-4 | Data generation + module docs | Synthetic datasets, DB schema |
| 5-6 | ASR/NLP or RAG or routing practice | Module implementation |
| 7-8 | Integration concepts, testing | Agent, API, UI |
| 9 | Evaluation methods | Metrics and experiments |
| 10 | Documentation, viva | Final integration and rehearsal |

## 7. How to Study (for viva readiness)

- After each resource, write a 5-line summary in your own words and one example.
- Implement a tiny practice exercise before integrating into the project.
- Explain the concept to a teammate without looking at notes; if you cannot, revisit.
- Map every concept to a file/function in the repository so you can point to it.
