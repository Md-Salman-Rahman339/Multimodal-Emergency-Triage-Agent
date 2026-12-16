# Component Interactions

Components communicate through contracts in `core/`. ASR, LLM, retriever, routing/resource providers, and repositories are injected so offline tests can replace external dependencies. The agent may only select resources returned by its tools.