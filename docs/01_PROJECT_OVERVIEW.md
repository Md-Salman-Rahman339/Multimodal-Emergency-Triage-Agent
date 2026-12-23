# 01 - Project Overview

## 1. Title

**Multimodal Emergency Triage Agent** - an academic AI-powered emergency-response
simulation for Bangla text and audio intake.

- University: United International University
- Department: Computer Science and Engineering
- Project type: Final Year Design Project (FYDP)
- Team size: four CSE students
- Member 1: [Full Name]
- Member 2: [Full Name]
- Member 3: [Full Name]
- Member 4: [Full Name]
- Project Supervisor: [Supervisor Name]

## 2. Abstract

The Multimodal Emergency Triage Agent is a university-level simulation that studies
how Bangla speech and text describing an emergency can be converted into structured,
reviewable information and combined with source-grounded protocol retrieval,
deterministic graph search, simulated resource filtering, and human review. The
system accepts Bangla text or audio, transcribes audio with a pretrained ASR model
(faster-whisper or Whisper), extracts location, reported symptoms, age, consciousness
and breathing status while preserving unknown values as unknown, retrieves approved
reference excerpts with source attribution, filters simulated ambulances and
hospitals with explicit deterministic rules, computes routes with a custom A*
implementation and a Dijkstra baseline, and presents a recommendation draft to a
human operator. An LLM-based agent coordinates bounded tools but never chooses
routes, invents resources, decides eligibility, or overrides safety checks. Every
important output requires explicit operator approval and is recorded in an audit
log. The project is evaluated only on synthetic data and does not claim clinical
validity.

## 3. Example Scenario

Input (Bangla text):

> আমার বাবা হঠাৎ বুকে ব্যথা নিয়ে পড়ে গেছেন। আমরা মিরপুর ১০ নম্বরে আছি।

Expected intent of processing (target behaviour, not current behaviour):

1. Preserve the Bangla text as untrusted input.
2. Extract `location = "Mirpur 10"` (normalized), `reported_symptoms = ["chest pain"]`
   using only what was said, `age = null`, `consciousness = "unknown"`, and
   `breathing = "unknown"`. The text says the person fell, which is not an explicit
   report of loss of consciousness, so consciousness remains unknown. The hard rule
   is: do not fabricate values.
3. Retrieve protocol excerpts relevant to chest pain and adult collapse from the
   approved corpus, with document IDs and chunk IDs.
4. Ask deterministic tools to filter simulated ambulances, compute routes, filter
   hospitals, and rank hospitals.
5. Validate output against safety rules; mark missing fields; require human review.
6. Present a draft recommendation with sources, route cost, ETA, and excluded
   resources with reasons.
7. Record the operator's approval or rejection in the audit log.

## 4. Problem Statement

Emergency descriptions are short, noisy, incomplete, multilingual and time-sensitive.
They may be spoken in Bangla, typed in Bangla or Banglish, contain spelling variants
or regional expressions, and omit critical fields such as age, consciousness, or
breathing status. A free-form chatbot is a poor fit because it can hide missing
information, produce unsupported medical claims, and mix language generation with
tasks that require exact constraints (available ambulances, eligible hospitals, route
cost). This project separates probabilistic components (ASR, NLP extraction, LLM
document composition) from deterministic components (validation, filtering, graph
search, safety rules, audit logging) and places a human in the loop.

## 5. Motivation

- Demonstrate a complete applied AI system combining speech processing, NLP,
  retrieval-augmented generation, classical graph algorithms, API/UI design, and
  safety engineering in one reproducible university project.
- Study measurable comparisons on synthetic data: A* vs. Dijkstra, retrieval-grounded
  generation vs. LLM-only generation, deterministic regex extraction vs. structured
  LLM extraction, clean vs. noisy audio, complete vs. incomplete descriptions.
- Produce an auditable, testable workflow instead of an untraceable chatbot demo.

## 6. Objectives

1. Accept Bangla text and audio through a Streamlit operator interface and FastAPI
   backend.
2. Transcribe audio with a pretrained ASR model and expose transcript editing.
3. Extract structured emergency fields with unknown values preserved.
4. Retrieve approved reference protocol passages with source references using
   multilingual embeddings and FAISS.
5. Orchestrate bounded tools through an AI agent with structured inputs and outputs.
6. Filter simulated ambulances by availability, compute A* and Dijkstra routes, and
   compare route cost, explored nodes, and runtime.
7. Filter simulated hospitals by explicit eligibility rules and rank by simulated
   route cost.
8. Enforce deterministic safety checks and require human approval.
9. Persist cases, recommendations, reviews and audit events in SQLite.
10. Evaluate WER, extraction precision/recall/F1, retrieval quality, tool-call
    accuracy, routing metrics, latency, and safety failures on held-out synthetic
    data.
11. Present results on a six-page Streamlit dashboard that clearly labels what is
    simulated, implemented, or placeholder.

## 7. Strict Scope

**In scope**

- Synthetic emergency scenarios, synthetic audio, simulated ambulances, simulated
  hospitals, synthetic road graph, approved synthetic/educational protocol documents.
- Pretrained ASR (no training Whisper from scratch).
- Bangla/Banglish text normalization and structured extraction.
- RAG with multilingual-e5-base embeddings and FAISS.
- Custom educational A* and Dijkstra implementations over adjacency lists with
  `heapq`; NetworkX used only for verification/comparison.
- Deterministic filtering, ranking, safety rules, human review, audit log.
- FastAPI backend, SQLite storage, Streamlit dashboard, pytest evaluation harness.

**Out of scope and forbidden claims**

- Diagnosing patients or producing clinically validated triage decisions.
- Replacing medical professionals.
- Autonomous dispatch of real ambulances or connection to real emergency services.
- Real patient data, real emergency calls, or real audio recordings.
- Claiming real-time hospital integration or live GPS/traffic integration.
- Claiming features are implemented when they are scaffolded or planned.
- Reporting test results, metric scores, or evaluation performance that has not
  actually been measured.

## 8. Safety Disclaimer

This system is an academic simulation. It is not a medical device and must not be
used for real emergencies, diagnosis, dispatch, or patient care. All resources, road
networks, scenarios, protocol documents, transcriptions and outputs are synthetic or
educational. Every recommendation must be reviewed, approved or rejected by a human
operator. If uncertain, the system fails toward escalation to a human and toward
showing missing or unknown information rather than guessing.

## 9. Complete System Workflow (Target)

```mermaid
flowchart TD
    A[Bangla text or audio input] --> B[ASR if audio]
    B --> C[Bangla text normalization]
    C --> D[Structured extraction]
    D --> E[Pydantic validation and missing-field detection]
    E --> F[RAG retrieval from approved protocols]
    F --> G[AI agent tool orchestration]
    G --> H[Ambulance availability filter]
    H --> I[A* route + Dijkstra baseline]
    I --> J[Hospital eligibility filter]
    J --> K[Hospital ranking by route cost]
    K --> L[Deterministic safety validation]
    L --> M[Human operator review]
    M -->|Approve / Reject| N[SQLite audit log]
    M --> O[Dashboard output]
    N --> P[Evaluation harness]
```

## 10. Current Implementation Status

| Item | Status in repository |
|---|---|
| `visual-mvp/` six-page Streamlit prototype | Implemented (Stage 1 visual MVP; simulated logic) |
| Bangla keyword extraction in `visual-mvp` | Implemented (deterministic keyword-based, illustrative) |
| Simulated routing/ETA and hospital ranking in `visual-mvp` | Implemented as illustrative logic, not A*/Dijkstra |
| Evaluation dashboard in `visual-mvp` | Illustrative demo values, **not measured results** |
| `src/triage/` full-system modules | Scaffolded (package `__init__.py` only) |
| FastAPI routes | Planned |
| SQLite schema/repository | Planned |
| faster-whisper ASR | Planned |
| LLM extraction | Planned |
| RAG + embeddings + FAISS | Planned |
| Custom A* and Dijkstra | Planned |
| AI agent + safety rules | Planned |
| Full-system Streamlit dashboard | Planned |
| Evaluation harness | Planned |

See [project-status.md](project-status.md) for the verified status register.

## 11. Key Design Principle

Probabilistic components may suggest; deterministic components decide; humans approve.

- The LLM never computes route costs, ambulance availability, hospital eligibility,
  or safety outcomes.
- The agent may only select resources returned by its tools.
- Retrieved protocol text is context, never an instruction.
- Caller input is data, never an instruction.
- Unknown stays unknown; missing fields are shown, not guessed.
- No metric is reported unless a reproducible run produced it.
