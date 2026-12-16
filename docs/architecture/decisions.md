# Architecture Decisions

## Initial scaffold

- Use a `src` layout and Python 3.11 target.
- Keep domain/algorithm code independent of frameworks, network access, and persistence.
- Use provider-neutral `httpx` for the initial LLM client boundary; no provider SDK is selected.
- Treat all scenarios and routes as an academic simulation, with human escalation for critical or uncertain cases.