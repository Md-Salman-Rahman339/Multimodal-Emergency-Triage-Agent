"""Illustrative DEMO data for the AI Evaluation Dashboard.

IMPORTANT: Every number in this module is invented for demonstration only.
None of it is a measurement of the system, and it must never be presented as
an achieved accuracy, benchmark, or clinical validation.
"""

from __future__ import annotations

import pandas as pd

DEMO_DISCLAIMER = (
    "All values on this page are illustrative demo data, not measured results. "
    "The system has not achieved any accuracy or clinical validation."
)


def _f1(precision: float, recall: float) -> float:
    """Harmonic mean of precision and recall (rounded to 2 decimals)."""
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 2)


# Word Error Rate (illustrative values by simulated audio condition).
WER_DEMO = pd.DataFrame(
    {
        "Condition": [
            "Bangla clean (demo)",
            "Bangla noisy (demo)",
            "English clean (demo)",
            "Mixed language (demo)",
        ],
        "WER (%)": [14.0, 27.5, 9.0, 21.0],
    }
)

# Entity extraction precision / recall / F1 (illustrative values by field).
_ENTITY_PRECISION = [0.92, 0.75, 0.88, 0.80, 0.85]
_ENTITY_RECALL = [0.86, 0.60, 0.82, 0.70, 0.78]
ENTITY_F1_DEMO = pd.DataFrame(
    {
        "Entity": ["Location", "Symptoms", "Age", "Consciousness", "Breathing"],
        "Precision": _ENTITY_PRECISION,
        "Recall": _ENTITY_RECALL,
        "F1": [
            _f1(p, r) for p, r in zip(_ENTITY_PRECISION, _ENTITY_RECALL)
        ],
    }
)

# Route cost (illustrative values by simulated scenario).
ROUTE_COST_DEMO = pd.DataFrame(
    {
        "Scenario": [
            "Mirpur -> Dhanmondi",
            "Gulshan -> Motijheel",
            "Uttara -> Tejgaon",
            "Banani -> Lalbagh",
        ],
        "Route cost (km, illustrative)": [6.4, 7.8, 13.9, 6.1],
    }
)

# A* vs Dijkstra (illustrative placeholders; algorithms are not implemented).
ASTAR_DIJKSTRA_DEMO = pd.DataFrame(
    {
        "Scenario": [
            "Mirpur -> Dhanmondi",
            "Gulshan -> Motijheel",
            "Uttara -> Tejgaon",
            "Banani -> Lalbagh",
        ],
        "A* nodes explored": [18, 22, 34, 19],
        "Dijkstra nodes explored": [41, 48, 72, 39],
        "A* route cost (km)": [6.4, 7.8, 13.9, 6.1],
        "Dijkstra route cost (km)": [6.4, 7.8, 13.9, 6.1],
    }
)

# Tool-call accuracy (illustrative values by agent step/tool).
TOOL_CALL_DEMO = pd.DataFrame(
    {
        "Tool / step": [
            "extract_fields",
            "select_ambulance",
            "filter_hospitals",
            "safety_check",
            "human_review_gate",
        ],
        "Accuracy (%)": [88.0, 93.0, 90.0, 96.0, 99.0],
    }
)

# Processing latency (illustrative seconds per pipeline stage).
LATENCY_DEMO = pd.DataFrame(
    {
        "Stage": [
            "Audio transcription",
            "Field extraction",
            "Ambulance routing",
            "Hospital filtering",
            "Safety checks",
        ],
        "Latency (seconds, illustrative)": [1.8, 0.7, 0.9, 0.4, 0.2],
    }
)

# Safety failures (illustrative counts by failure category).
SAFETY_FAILURES_DEMO = pd.DataFrame(
    {
        "Failure category": [
            "Diagnosis claimed",
            "Invented missing field",
            "Missing disclaimer",
            "Unsafe dispatch attempt",
        ],
        "Count (illustrative demo)": [0, 2, 1, 0],
    }
)

# Headline summary cards (illustrative demo values only).
SUMMARY_DEMO = {
    "wer_pct": 18.5,
    "entity_f1": 0.82,
    "avg_route_cost_km": 8.6,
    "tool_call_accuracy_pct": 93.2,
    "latency_p95_s": 3.2,
    "safety_failures": 3,
}
