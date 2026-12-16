# System Architecture

The academic simulation is organized around injected interfaces: Bangla text/audio input, extraction, protocol retrieval, constrained resource selection and simulated routing, safety review, and presentation through API/UI. Domain contracts live in `src/triage/core`; no real dispatch or patient data is in scope.