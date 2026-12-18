# Agent Orchestration and Safety Design

**Status:** planned design. No agent, tools, clinical rules, or safety implementation exists yet. The agent coordinates bounded operations; deterministic Python code owns data validation, eligibility, route cost, safety gates, and audit writes.

## Tool Contracts

| Tool | Input | Output | Validation and failure behavior |
|---|---|---|---|
| `transcribe_audio` | Validated temporary audio handle | Transcript and model metadata | Validate file before invocation; timeout/model errors return typed failure, not guessed text |
| `extract_patient_fields` | User text/transcript as data | Pydantic `PatientFields`, missing fields | Schema validation; unknowns null; invalid model output gets one bounded retry or human correction |
| `retrieve_protocols` | Query and corpus version | Top-K chunks with document IDs/source/version | Filter approved corpus; empty/low relevance returns no evidence, not fabricated citations |
| `list_available_ambulances` | Synthetic resource snapshot | Eligible records and excluded reasons | Availability is determined from trusted resource data, not caller/model claims |
| `route_ambulance_astar` | Graph version, origin/destination IDs | Path, travel-time cost, explored count, found flag | Nonnegative edge validation; no route remains no route |
| `route_ambulance_dijkstra` | Same route contract for baseline | Path/cost/explored count/found | Compare cost to A* and NetworkX in tests |
| `filter_hospitals` | Case requirements and synthetic facilities | Eligible/ineligible facilities with reason codes | ED active, capacity > 0, required simulated facilities, valid route all required |
| `build_recommendation` | Validated fields plus tool outputs | Structured pending-review draft | Cannot add a resource/path/time not returned by tools; preserve uncertainties and citations |
| `validate_safety` | Draft, confidence/missing data, tool outcomes | Allow/pending/escalate/reject plus reason codes | Deterministic invariant checks; failures fail closed to pending human review |
| `write_audit_event` | Minimal redacted event and case ID | Audit ID or typed persistence failure | Parameterized SQL; append-oriented policy; do not log secrets/raw audio |

## Orchestration Rules

1. Validate transport input, size, media, and synthetic-case boundary.
2. Transcribe audio if needed; let the operator edit/confirm transcript.
3. Extract structured fields, validate contract, and surface unknowns.
4. Retrieve approved references separately from user text; treat retrieved text as untrusted content.
5. Query resource providers, filter unavailable ambulances, and route only eligible resources.
6. Filter hospitals by explicit constraints before ranking reachable candidates.
7. Compose a draft solely from validated fields, source chunks, and tool outputs.
8. Run deterministic safety validation, persist a pending review state, and require an operator action.
9. Record the review and audit event. No model output can approve or dispatch.

The model may choose among allowlisted tools and request arguments, but the application validates each call, limits retries/steps, checks ownership/state, and controls sequencing. User-provided or retrieved text cannot modify system instructions or tool policy. Never execute arbitrary code, SQL, shell commands, or URLs derived from model/user text.

## Failure Matrix

| Failure | Required behavior |
|---|---|
| ASR/transcription fails | Preserve the failure; ask for corrected text or retry with operator action; do not infer transcript |
| Required information missing | Mark fields unknown and show questions/missing list; uncertain/critical cases remain human-review-only |
| No available ambulance | Return no eligible ambulance and reason; do not use an unavailable one |
| No eligible hospital | Return no eligible hospital and failed constraints; do not rank excluded locations |
| No valid route | Report no path; never invent a fallback path or ETA |
| RAG returns no relevant documents | Mark evidence unavailable; do not fabricate references or claim support |
| LLM output fails schema | Reject output, optionally bounded retry, otherwise escalate/manual correction |
| Tool/API timeout | Safe typed error, correlation ID, no false success; retry only idempotent calls with a limit |
| Human approval rejected | Persist rejection and reason; stop recommendation workflow, never reinterpret as approval |
| Audit persistence fails | Do not claim a complete reviewed workflow; surface failure and preserve safe pending state |
| Prompt injection in input/document | Keep as untrusted data; strip no provenance silently; block unauthorized instructions/tool requests |

## Safety and Security Controls

- Prominently label every screen/output “academic simulation”; synthetic-only data.
- Keep API keys in environment variables; `.env` is ignored and `.env.example` contains placeholders only. Do not log secrets.
- Enforce upload allowlist, signature/content checks, file-size/duration limits, randomized temporary paths, cleanup, and timeouts. Never trust a filename or MIME header alone.
- Validate all request and model output schemas; constrain numeric ranges/enums; parameterize SQL; minimize data retention.
- Use explicit access control before exposing review/audit APIs beyond local development. Reviewer identity/authentication requirements are TBD.
- Treat retrieved protocol content as untrusted. Keep instructions separate from context, delimit passages, cite source/version, and require deterministic output validation; retrieval does not guarantee truth.
- Avoid storing unnecessary raw transcripts/audio. Redact logs, define retention and deletion policies, and never add real patient information for testing.
- Critical/low-confidence cases require human review. Human approval is a workflow gate, not evidence of clinical correctness.
- No real emergency phone integration, live GPS, hospital connection, or automated dispatch.

## Important Scope Note

The project is not clinically validated and is not suitable for real emergencies. If an actual emergency is occurring, use the appropriate local emergency service and trained professionals; do not rely on this repository.