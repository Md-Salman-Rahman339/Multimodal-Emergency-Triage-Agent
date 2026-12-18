# Project Blueprint

## Abstract

The Multimodal Emergency Triage Agent is a proposed academic simulation for studying how Bangla text and audio intake can be converted into structured, reviewable information and combined with retrieved reference material and deterministic graph/resource algorithms. The intended workflow transcribes audio with a pretrained ASR model, extracts fields while retaining unknowns, retrieves source-linked passages, filters synthetic resources, compares routes, and presents an explanation for human review. The language model coordinates bounded tools; it does not calculate routes, create resources, or override safety rules. No clinical validation or live dispatch is in scope. The repository currently contains a scaffold only; implementation and measured evaluation remain planned.

## Introduction and Problem Statement

Emergency reports may be short, noisy, incomplete, or expressed in Bangla and Banglish. A conventional free-form chatbot can obscure missing information, provide unsupported claims, and mix probabilistic language generation with tasks that require exact constraints. This project proposes a modular workflow that separates probabilistic recognition/extraction from deterministic validation, graph search, eligibility filtering, and human approval.

**Motivation:** demonstrate integration of speech processing, NLP, retrieval-augmented generation, classical search, API/UI design, and safety engineering in a reproducible university project.

**Academic contribution:** a documented, testable comparison of alternatives (for example, A* against Dijkstra, regex against structured LLM extraction, and retrieval-grounded generation against an LLM-only baseline) on synthetic data. Results are not available yet.

## Users and Objectives

The intended users are student developers, evaluators, and an operator in a controlled demonstration. The intended operator reviews the synthetic case and decides whether to approve or reject a recommendation.

1. Accept Bangla text and audio as alternative input paths.
2. Extract location, age, reported symptoms, consciousness, and breathing status with unknowns kept null.
3. Retrieve relevant approved reference excerpts and show their source.
4. Route over a synthetic weighted graph and filter unavailable resources before ranking.
5. Explain deterministic eligibility and route outcomes.
6. Require operator review for important, uncertain, or incomplete cases and log the review.
7. Measure behavior on reproducible, held-out synthetic evaluation data.

## Scope and Limitations

**In scope:** synthetic scenarios, simulated ambulances/hospitals/roads, pretrained ASR integration, structured extraction, retrieval, custom educational A*/Dijkstra implementations, deterministic filtering, human review, audit logging, offline tests, and measured research comparisons.

**Out of scope:** medical diagnosis or clinically validated triage, real patient records/audio, ambulance dispatch, emergency telephone services, live GPS/traffic, real hospital capacity/admission systems, and autonomous clinical decisions. Educational references are not a substitute for approved operational protocols.

The system can fail because of ASR errors, code-switching, ambiguous place names, incomplete inputs, source quality, retrieval mismatch, model hallucination, graph/data assumptions, or software faults. A confidence score is not a calibrated probability unless calibration is explicitly measured. Unknown information must remain unknown, and uncertainty must be visible to the operator.

## Functional Requirements

All requirements below are **Planned**; no production workflow exists yet. The processing/output descriptions define intended behavior, not current API behavior.

| ID | Purpose | Expected input | Planned processing | Planned output |
|---|---|---|---|---|
| FR-01 | Receive text descriptions | Bangla/Banglish text | Validate size/encoding; treat content as untrusted data | Accepted text or validation error |
| FR-02 | Receive audio | Uploaded audio file | Enforce allowed media types, byte limit, and safe temporary-file handling | Accepted audio reference or validation error |
| FR-03 | Transcribe speech | Valid audio | Invoke injected faster-whisper adapter | Transcript, language/model metadata, or explicit failure |
| FR-04 | Extract patient-related fields | Text/transcript | Rules baseline and structured extraction; validate with Pydantic | Location, age, symptoms, consciousness, breathing, unknowns |
| FR-05 | Show missing information | Validated fields | Compare required-for-workflow fields to present values | Explicit missing/unknown list; no inferred patient facts |
| FR-06 | Retrieve references | Query and approved corpus | Embed query, retrieve top-K relevant chunks, retain metadata | Source-linked excerpts and relevance metadata |
| FR-07 | Calculate routes | Graph, origin, destination | Run deterministic A* and Dijkstra over nonnegative travel-time edges | Valid paths/costs, or no-path result |
| FR-08 | Exclude unavailable ambulances | Synthetic ambulance records | Filter availability/status first | Eligible candidates and excluded reasons |
| FR-09 | Recommend eligible hospitals | Hospital constraints and route results | Filter active ED, capacity, required simulated facilities, valid route; rank by ETA | Eligible ranked list and exclusion reasons |
| FR-10 | Generate a structured recommendation | Validated fields, tool outputs, sources | Compose only from validated inputs/tool results | Structured draft with reasons and uncertainty |
| FR-11 | Require human approval | Recommendation and case state | Gate completion on explicit operator action, with escalation policy | Approved/rejected/pending review state |
| FR-12 | Save audit events | Case, tool outcomes, reviewer action | Persist minimal, redacted, ordered events | Audit record identifier/status |
| FR-13 | Evaluate system behavior | Held-out synthetic dataset | Calculate defined metrics and comparisons | Reproducible measured summary, or empty state when unavailable |

## Non-functional Requirements and Verification

| Requirement | Design target | Verification approach |
|---|---|---|
| Reliability | Fail closed on invalid contracts; explicit no-route/no-resource outcomes | Unit/integration tests for malformed inputs and adapter failures |
| Performance | Establish measured baselines before setting thresholds | Record hardware/model/config and p50/p95 over a fixed synthetic workload; no target yet |
| Maintainability | Keep domain contracts and deterministic algorithms independent from frameworks | Import-boundary review, Ruff, MyPy, focused tests |
| Security | Minimize retained data; validate uploads; parameterize SQL; externalize secrets | Security checklist, staged-file secret checks, validation tests |
| Usability | Keep unknowns, warnings, route reasons, and review state legible | Task-based student/operator walkthrough; usability findings documented |
| Explainability | Display input fields, sources, constraints, route cost, and review decisions | Trace each output field to its input, tool result, or source in tests |
| Reproducibility | Version synthetic data, model identifiers, configuration, and seeds | Repeat evaluation with fixed seed/config and compare artifacts |
| Error handling | Return safe, typed errors without leaking prompts, keys, or stack traces | Fault injection for ASR, retrieval, LLM, database, and API boundaries |
| Scalability | Keep interfaces replaceable; no distributed architecture initially | Profile measured local workload before proposing infrastructure changes |

## Technology Stack

Declared package requirements are **not proof of a functioning integration**. “Declared” means present in `pyproject.toml`; “planned” means intended use. The project guidance recommends Python 3.11 while package metadata currently allows Python 3.10–3.12.

| Technology | Status/role | Why / alternatives |
|---|---|---|
| Python | Project language; Python 3.11 recommended | Accessible ecosystem for ML and APIs; alternatives include Java/TypeScript but not selected |
| VS Code | Team-recommended IDE | Python/Git workflow; any editor works |
| Git + GitHub | Repository workflow configured | Reviewable history and collaboration; hosted alternatives exist |
| Pydantic v2 | Declared; planned domain/API contracts | Runtime validation and typed schemas; alternatives: dataclasses plus manual checks |
| FastAPI + Uvicorn | Declared; API not implemented | Typed REST interface/OpenAPI support; alternatives: Flask/Django |
| faster-whisper | Declared; ASR not integrated | Runs pretrained Whisper efficiently; alternative: original Whisper or hosted ASR |
| LLM API via HTTPX | Provider-neutral boundary planned; provider TBD | Avoid provider SDK lock-in; provider and model must be selected and documented before integration |
| Sentence Transformers / multilingual-e5 | Declared; embedding pipeline planned | Multilingual semantic embeddings; alternatives: other multilingual embedding models or lexical retrieval |
| FAISS CPU | Declared; index not built | Local vector similarity search; alternatives: exact NumPy search or a managed vector store (unneeded initially) |
| Custom A* and Dijkstra | Planned educational implementations | Transparent algorithm comparison; NetworkX shortest-path routines can verify results |
| NetworkX | Declared; graph use not implemented | Graph construction and verification; alternative: custom adjacency list only |
| Streamlit + Plotly | Optional declared UI dependencies; UI is TODO | Fast student dashboard and charts; alternatives not justified for this scope |
| SQLite | Planned; no schema/repository exists | Local relational storage, standard-library driver; alternatives: JSON for prototypes or server DB if later justified |
| JSON / CSV | Planned synthetic dataset interchange | Simple, reviewable fixtures; alternatives: Parquet for larger measured datasets |
| Pandas + NumPy | Declared; data preparation planned | Dataset manipulation and numerical operations; standard library can suffice for small fixtures |
| Folium / PyDeck | Optional future map view; not declared | Map interaction only if a suitable synthetic map is available; a graph/table view may be sufficient |
| pytest | Declared in development extras | Offline unit/integration tests; standard-library unittest is an alternative |
| JiWER | Optional declared evaluation dependency | WER calculation; manual metric implementations need careful normalization |
| scikit-learn | Optional declared evaluation dependency | Classification metrics; simple metrics can be implemented directly |
| Docker/Kubernetes | Not selected | Local Python is adequate for initial academic demonstration; do not add without a concrete deployment need |

## Official Learning Resources

Read in the phase where the concept is introduced; URLs below are the sources supplied for this project. Provider/model-specific API documentation remains TBD until selected.

| Resource | Learn first / why | Phase |
|---|---|---|
| [Python tutorial](https://docs.python.org/3/tutorial/) | Functions, data structures, modules, exceptions; implementation language | 1–2 |
| [Git documentation](https://git-scm.com/doc) | Branching, commits, merge/review basics | 2 |
| [FastAPI tutorial](https://fastapi.tiangolo.com/tutorial/) | Request models, validation, dependency injection, errors | 5 |
| [Streamlit documentation](https://docs.streamlit.io/) | Forms, session state, upload controls, layout | 6 |
| [Pydantic documentation](https://pydantic.dev/docs/validation/latest/get-started/) | Models, validation, serialization | 3–5 |
| [OpenAI Whisper](https://github.com/openai/whisper) | Whisper model behavior and task/language context | 7 |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Inference API, compute types, model loading | 7 |
| [Sentence Transformers](https://sbert.net/) | Embedding APIs and similarity | 7 |
| [multilingual-e5-base](https://huggingface.co/intfloat/multilingual-e5-base) | Model card, supported usage, query/passage conventions | 7 |
| [FAISS](https://faiss.ai/) | Index types, add/search, metric configuration | 7 |
| [NetworkX](https://networkx.org/documentation/stable/) | Graph construction and shortest-path verification | 7 |
| [SQLite](https://www.sqlite.org/docs.html) | SQL, constraints, transactions, indexes | 4–5 |
| [Pandas](https://pandas.pydata.org/docs/) | Loading and validating tabular synthetic data | 4, 9 |
| [NumPy](https://numpy.org/doc/) | Arrays and vector calculations | 7, 9 |
| [Plotly](https://plotly.com/python/) | Evaluation charts | 6, 9 |
| [pytest](https://docs.pytest.org/en/stable/) | Fixtures, parametrization, test organization | 2, 9 |
| [JiWER](https://github.com/jitsi/jiwer) | WER normalization and calculation | 9 |
| [scikit-learn](https://scikit-learn.org/stable/) | Precision, recall, F1 and confusion matrices | 9 |
| [OpenAI API](https://developers.openai.com/api/docs/) | Read only if OpenAI is selected; credentials/provider remain TBD | 7 |
| [A* introduction](https://www.redblobgames.com/pathfinding/a-star/introduction.html) | Search mechanics, heuristics, path reconstruction | 1, 7 |
| [NetworkX shortest paths](https://networkx.org/documentation/stable/reference/algorithms/shortest_paths.html) | Verify graph algorithm results and assumptions | 7 |
| [Hugging Face RAG cookbook](https://huggingface.co/learn/cookbook/rag_zephyr_langchain) | End-to-end RAG concepts; adapt without adopting unnecessary frameworks | 7 |
| [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling/) | Structured tool calls; provider-specific, use only if applicable | 7 |