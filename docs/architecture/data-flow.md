# Data Flow

## Status

This is the proposed workflow; no end-to-end implementation currently exists.

1. Accept bounded synthetic Bangla text or validated audio.
2. For audio, transcribe with the planned pretrained ASR adapter and permit transcript correction.
3. Extract location, age, reported symptoms, consciousness, and breathing status. Preserve unknowns as null; validate the structure.
4. Retrieve relevant chunks only from an approved, versioned reference corpus and keep citation metadata.
5. Filter unavailable simulated ambulances before calculating routes. Apply hospital constraints before ETA ranking.
6. Compose a pending draft using only validated fields, retrieved evidence, and deterministic tool results.
7. Run safety rules; critical, incomplete, low-confidence, or failed-tool cases remain pending/escalated.
8. Present the draft for human review; record approval/rejection and minimal redacted audit events.

Unknown location, no eligible resource, no valid route, empty retrieval, invalid model output, or API/storage failure must remain explicit. No generated result may invent patient facts, citations, routes, or travel times. See [detailed diagrams](diagrams.md) and [failure handling](../agent-and-safety.md).