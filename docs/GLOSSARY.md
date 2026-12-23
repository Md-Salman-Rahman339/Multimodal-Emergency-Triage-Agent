# Glossary

| Term | Meaning in this project |
|---|---|
| Academic simulation | A system built for study/demonstration with synthetic data; not a medical device, not for real emergencies |
| Admissible heuristic | A heuristic `h(n)` that never overestimates true cost from `n` to goal; required for A* optimality |
| Agent | Orchestration layer (M3) that runs allowlisted tools and composes a draft; no authority over facts or approval |
| Ambulance recommendation | Deterministic selection of an available simulated ambulance plus route and excluded reasons |
| ASR | Automatic Speech Recognition; audio to text (faster-whisper here) |
| A* | Best-first shortest path ordered by `f(n) = g(n) + h(n)` |
| Audit log | Append-only ordered events per case stored in SQLite |
| Banglish | Bangla written with Latin script or mixed with English |
| Baseline | Reference method for comparison (Dijkstra, regex extraction, LLM-only, clean audio) |
| Chunk | A retrievable passage from a protocol document with stable `chunk_id` |
| Cosine similarity | Dot product of L2-normalized vectors; semantic ranking signal |
| CSP | Constraint Satisfaction Problem; **not** used; hospital selection is rule-based filtering + ranking |
| Dijkstra | Uniform-cost shortest path baseline; optimal for non-negative weights |
| Embedding | Dense vector representation of text from multilingual-e5-base |
| E5 prefixes | `query: ` and `passage: ` prefixes required by multilingual-e5 |
| FAISS | Library for local vector similarity search (`IndexFlatIP`) |
| g(n) | Exact best known cost from source to `n` |
| h(n) | Heuristic estimate from `n` to goal |
| f(n) | `g(n) + h(n)`; A* priority |
| Hallucination | Model output unsupported by input/sources; guarded against by validation/fallback |
| Human review gate | State transition requiring explicit operator approve/reject; system never self-approves |
| Hybrid extraction | Combining regex and LLM extraction with documented precedence/conflict flags |
| Invalid tool call | Tool name/args rejected by schema validation |
| JiWER | WER calculation library |
| Multimodal | Bangla text and audio inputs in this project |
| p50 / p95 | 50th / 95th percentile latency over measured runs |
| Precision / Recall / F1 | `TP/(TP+FP)`, `TP/(TP+FN)`, harmonic mean |
| Prompt injection | Instructions hidden in untrusted text/retrieved docs; treated as data |
| RAG | Retrieval-Augmented Generation; retrieve sources then compose grounded output |
| ReAct | Reasoning + acting pattern; not implemented as autonomous LLM loop here; control flow is deterministic Python |
| Route cost | Simulated travel time in minutes over graph edges |
| Safety rule (SR-##) | Deterministic guardrail with test coverage |
| Simulated resource | Synthetic ambulance/hospital/graph data; no real integration |
| Split | Frozen dev/held-out scenario partition by template family |
| SQLite | Local relational database used for persistence and audit |
| Structured output | Model output constrained/validated by Pydantic schema |
| Tool registry | Allowlist mapping tool names to validated inputs/outputs |
| Top-K | Number of retrieved chunks returned |
| WER | Word Error Rate `(S+D+I)/N` |
| Worker / work package | One member's owned module + tests + docs + integration duties |
| visual-mvp | Existing Stage 1 self-contained Streamlit prototype in `visual-mvp/` |
