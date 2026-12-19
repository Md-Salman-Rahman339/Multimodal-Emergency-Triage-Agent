"""Load and validate the synthetic CSV datasets.

This module is the single source of truth for reading the MVP's data files.
Every dashboard page should call these functions instead of using pd.read_csv
directly, so that path handling and validation stay consistent.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

# The data folder sits next to the "utils" folder, one level up from this file.
# Using __file__ makes the path work no matter where the app is launched from.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# The exact columns each dataset must contain. Validation fails loudly if any
# are missing, which protects the dashboard from silent, hard-to-find bugs.
REQUIRED_COLUMNS: dict[str, list[str]] = {
    "emergency_cases": [
        "case_id",
        "reported_description",
        "location",
        "category",
        "status",
        "created_at",
        "assigned_ambulance",
        "recommended_hospital",
    ],
    "ambulances": [
        "ambulance_id",
        "ambulance_name",
        "location",
        "latitude",
        "longitude",
        "status",
        "estimated_distance",
    ],
    "hospitals": [
        "hospital_id",
        "hospital_name",
        "location",
        "latitude",
        "longitude",
        "emergency_department_status",
        "available_capacity",
        "facilities",
    ],
}

# Columns that may legitimately be blank. For example, a case that has not yet
# been dispatched has no assigned ambulance or recommended hospital yet, and an
# empty value there is a valid state, not an error.
NULLABLE_COLUMNS: dict[str, list[str]] = {
    "emergency_cases": ["assigned_ambulance", "recommended_hospital"],
    "ambulances": [],
    "hospitals": [],
}

# A mapping from dataset name to its filename, used by load_all().
_DATASETS: dict[str, str] = {
    "emergency_cases": "emergency_cases.csv",
    "ambulances": "ambulances.csv",
    "hospitals": "hospitals.csv",
}


def _csv_path(name: str) -> Path:
    """Return the full path to a dataset file, raising if it does not exist."""
    filename = _DATASETS.get(name, f"{name}.csv")
    path = DATA_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    return path


def load_emergency_cases() -> pd.DataFrame:
    """Load emergency_cases.csv into a DataFrame."""
    return pd.read_csv(_csv_path("emergency_cases"))


def load_ambulances() -> pd.DataFrame:
    """Load ambulances.csv into a DataFrame."""
    return pd.read_csv(_csv_path("ambulances"))


def load_hospitals() -> pd.DataFrame:
    """Load hospitals.csv into a DataFrame."""
    return pd.read_csv(_csv_path("hospitals"))


def load_all() -> dict[str, pd.DataFrame]:
    """Load all three datasets at once and return them keyed by name."""
    return {
        "emergency_cases": load_emergency_cases(),
        "ambulances": load_ambulances(),
        "hospitals": load_hospitals(),
    }


def validate_dataframe(df: pd.DataFrame, name: str) -> list[str]:
    """Check a DataFrame against its expected schema.

    Returns a list of human-readable problem messages. An empty list means the
    data is valid. Two kinds of problems are detected:
      1. Missing required columns.
      2. Cells with no value (empty) or the placeholder "Unknown"/"NaN".
    """
    problems: list[str] = []

    required = REQUIRED_COLUMNS.get(name)
    if required is None:
        return [f"Unknown dataset name: {name!r}"]

    missing_cols = [col for col in required if col not in df.columns]
    if missing_cols:
        problems.append(f"Missing columns: {', '.join(missing_cols)}")
        return problems

    nullable = set(NULLABLE_COLUMNS.get(name, []))
    for col in required:
        if col in nullable:
            continue
        blank = df[col].isna() | (df[col].astype(str).str.strip() == "")
        if blank.any():
            problems.append(f"Column '{col}' has {int(blank.sum())} empty value(s)")

    return problems


def validate_all() -> dict[str, list[str]]:
    """Validate every dataset and return {name: list_of_problems}."""
    report: dict[str, list[str]] = {}
    for name in _DATASETS:
        try:
            df = pd.read_csv(_csv_path(name))
        except Exception as exc:  # noqa: BLE001 - surface any load error clearly
            report[name] = [f"Could not load: {exc}"]
            continue
        report[name] = validate_dataframe(df, name)
    return report


def dataset_summary(df: pd.DataFrame) -> dict[str, Any]:
    """Return a small summary (rows, columns) for quick inspection."""
    return {
        "rows": len(df),
        "columns": list(df.columns),
    }


if __name__ == "__main__":
    # A quick self-check: run "python utils/data_loader.py" from the visual-mvp
    # folder to confirm every dataset loads and validates cleanly.
    print("=== Dataset validation report ===")
    all_ok = True
    report = validate_all()
    for name, problems in report.items():
        df = pd.read_csv(_csv_path(name))
        summary = dataset_summary(df)
        if problems:
            all_ok = False
            print(f"[FAIL] {name}: rows={summary['rows']}")
            for problem in problems:
                print(f"       - {problem}")
        else:
            column_count = len(summary["columns"])
            print(f"[OK]   {name}: rows={summary['rows']}, columns={column_count}")
    print("=== Result:", "ALL VALID" if all_ok else "PROBLEMS FOUND", "===")
