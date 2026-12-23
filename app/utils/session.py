"""Session-state helpers for the planned full-system Streamlit dashboard.

Only presentation state belongs here (operator id, current case id). Network,
database and model access must go through the API client. This module
intentionally contains no network, subprocess, or file-execution logic.
"""

# TODO(owner): implement session helpers per docs/16_FRONTEND_DESIGN.md
