"""Patient Information Extraction.

Implemented in Task 6. For now this page shows a placeholder.
"""

from __future__ import annotations

from utils.layout import render_page_header, render_placeholder

render_page_header(
    "Patient Information Extraction",
    "Deterministic, simulated extraction of structured fields from the report.",
)

render_placeholder(
    "Extraction workflow coming in Task 6",
    "This page will show location, reported symptoms, age, consciousness, breathing "
    "status, missing information, and an illustrative confidence score. The operator "
    "will be able to edit the extracted fields before saving. Unknown values stay Unknown.",
)
