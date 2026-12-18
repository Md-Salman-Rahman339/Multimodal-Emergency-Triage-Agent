# System Architecture

## Status

This is the target architecture, not an implemented workflow. The `src/triage/` subpackages currently contain only `__init__.py` files; the UI and scripts are TODO stubs. See the [verified status register](../project-status.md).

## Layers

1. **Presentation:** planned six-page Streamlit dashboard for synthetic cases and operator review.
2. **API:** planned FastAPI transport with Pydantic request/response contracts.
3. **AI processing:** injected faster-whisper, extraction, embedding, retrieval, and provider-neutral LLM adapters.
4. **Algorithm engine:** deterministic A*/Dijkstra, availability filtering, hospital eligibility, and ranking.
5. **Orchestration and safety:** allowlisted tool calls, policy checks, escalation, and mandatory human review.
6. **Storage:** planned SQLite repositories/audit events; FAISS vectors plus separate source metadata.

Data moves through these layers using typed contracts; errors use explicit states and cannot be converted into a successful recommendation. Framework/network/model imports belong in adapters, not pure domain algorithms. Deterministic calculations never belong to LLM reasoning. The planned end-to-end view is in [architecture diagrams](diagrams.md); the detailed target contracts are in the [project blueprint](../project-blueprint.md).

The system is an academic simulation only. It must not diagnose, dispatch real ambulances, connect to emergency services, use real patient information, or claim clinical validation.