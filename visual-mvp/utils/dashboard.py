"""Pure data-preparation helpers for the Emergency Control Center dashboard.

These functions only read pandas DataFrames and return numbers/frames. They do
not touch Streamlit, which keeps them easy to test and reuse.
"""

from __future__ import annotations

import pandas as pd

# Columns shown in the "Recent Emergency Activity" table.
RECENT_ACTIVITY_COLUMNS = [
    "case_id",
    "created_at",
    "location",
    "category",
    "status",
    "assigned_ambulance",
    "recommended_hospital",
]


def _count_status(series: pd.Series, target: str) -> int:
    """Count rows whose status equals target, ignoring case and extra spaces."""
    normalized = series.astype(str).str.strip().str.lower()
    return int((normalized == target.strip().lower()).sum())


def compute_dashboard_metrics(
    cases_df: pd.DataFrame,
    ambulances_df: pd.DataFrame,
    hospitals_df: pd.DataFrame,
) -> dict[str, int]:
    """Calculate the five top-level dashboard metrics from the datasets."""
    return {
        "total_cases": int(len(cases_df)),
        "available_ambulances": _count_status(ambulances_df["status"], "Available"),
        "busy_ambulances": _count_status(ambulances_df["status"], "Busy"),
        "total_hospitals": int(len(hospitals_df)),
        "awaiting_review": _count_status(
            cases_df["status"], "Awaiting Human Review"
        ),
    }


def get_recent_cases(
    cases_df: pd.DataFrame,
    limit: int = 8,
    status_filter: str | None = None,
) -> pd.DataFrame:
    """Return the most recent cases (newest first) for the activity table.

    - Optionally filters to a single status (case-insensitive) before limiting.
    - Sorts by created_at descending; unparseable dates go last.
    - Replaces blank nullable fields (ambulance / hospital) with "Not assigned".
    """
    if cases_df.empty:
        return pd.DataFrame(columns=RECENT_ACTIVITY_COLUMNS)

    df = cases_df.copy()

    if status_filter is not None:
        mask = (
            df["status"].astype(str).str.strip().str.lower()
            == status_filter.strip().lower()
        )
        df = df[mask]

    df["_created_at_dt"] = pd.to_datetime(df["created_at"], errors="coerce")
    df = df.sort_values("_created_at_dt", ascending=False, na_position="last")
    df = df.head(limit)

    display = df[RECENT_ACTIVITY_COLUMNS].copy()
    for col in ("assigned_ambulance", "recommended_hospital"):
        cleaned = display[col].fillna("").astype(str).str.strip()
        display[col] = cleaned.replace({"": "Not assigned", "nan": "Not assigned"})

    return display.reset_index(drop=True)
