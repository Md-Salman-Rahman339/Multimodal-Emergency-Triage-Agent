"""Hospital Recommendation and Human Review.

Implemented in Task 8. For now this page shows a placeholder.
"""

from __future__ import annotations

from utils.layout import render_page_header, render_placeholder

render_page_header(
    "Hospital Recommendation",
    "Deterministic hospital filtering, ranking, and human operator review.",
)

render_placeholder(
    "Recommendation workflow coming in Task 8",
    "This page will filter hospitals by emergency-department status, available "
    "capacity, and required simulated facilities, then rank eligible options by "
    "illustrative travel time. Recommended and alternative hospitals will be shown "
    "with approve/reject controls stored in session state.",
)
