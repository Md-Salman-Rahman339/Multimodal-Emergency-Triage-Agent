"""AI Evaluation Dashboard — Task 9.

Every value shown on this page is illustrative DEMO data, not a measured
result. Nothing here is a claim about achieved accuracy or clinical validity.
"""

from __future__ import annotations

import streamlit as st

from utils.evaluation import (
    ASTAR_DIJKSTRA_DEMO,
    DEMO_DISCLAIMER,
    ENTITY_F1_DEMO,
    LATENCY_DEMO,
    ROUTE_COST_DEMO,
    SAFETY_FAILURES_DEMO,
    SUMMARY_DEMO,
    TOOL_CALL_DEMO,
    WER_DEMO,
)
from utils.layout import (
    render_metric_card,
    render_page_header,
    render_section_title,
)
from utils.visualization import (
    build_astar_dijkstra_demo_chart,
    build_entity_f1_demo_chart,
    build_latency_demo_chart,
    build_route_cost_demo_chart,
    build_safety_failures_demo_chart,
    build_tool_call_demo_chart,
    build_wer_demo_chart,
)

render_page_header(
    "AI Evaluation Dashboard",
    "Illustrative demo charts for the planned evaluation metrics.",
)

st.warning(f"IMPORTANT: {DEMO_DISCLAIMER}")


def _metric_section(title, figure, explanation_markdown: str) -> None:
    """Render one metric: chart on the left, explanation beside it on the right."""
    render_section_title(title)
    chart_col, info_col = st.columns([3, 2], gap="large")
    with chart_col:
        st.plotly_chart(figure, theme=None, width="stretch")
    with info_col:
        st.markdown(explanation_markdown)


# ---------------------------------------------------------------------------
# Summary metrics (illustrative demo values)
# ---------------------------------------------------------------------------
render_section_title("Summary Metrics (Illustrative Demo Values)")
row1 = st.columns(3)
with row1[0]:
    render_metric_card(
        "Word Error Rate (WER)",
        f"{SUMMARY_DEMO['wer_pct']}%",
        "Illustrative demo — not measured",
        "pending",
    )
with row1[1]:
    render_metric_card(
        "Entity Extraction F1",
        f"{SUMMARY_DEMO['entity_f1']:.2f}",
        "Illustrative demo — not measured",
        "neutral",
    )
with row1[2]:
    render_metric_card(
        "Average Route Cost",
        f"{SUMMARY_DEMO['avg_route_cost_km']} km",
        "Illustrative demo — not measured",
        "neutral",
    )
row2 = st.columns(3)
with row2[0]:
    render_metric_card(
        "Tool-Call Accuracy",
        f"{SUMMARY_DEMO['tool_call_accuracy_pct']}%",
        "Illustrative demo — not measured",
        "neutral",
    )
with row2[1]:
    render_metric_card(
        "Processing Latency (p95)",
        f"{SUMMARY_DEMO['latency_p95_s']} s",
        "Illustrative demo — not measured",
        "neutral",
    )
with row2[2]:
    render_metric_card(
        "Safety Failures",
        str(SUMMARY_DEMO["safety_failures"]),
        "Illustrative demo — not measured",
        "critical",
    )

# ---------------------------------------------------------------------------
# Metric sections (chart + explanation)
# ---------------------------------------------------------------------------
_metric_section(
    "Word Error Rate (WER) — illustrative demo",
    build_wer_demo_chart(WER_DEMO),
    "**What it means:** WER measures speech-to-text mistakes by comparing the "
    "transcript with the correct words: `WER = (substitutions + deletions + "
    "insertions) / total words`. Lower is better (0% = perfect). "
    "*The values shown are demo data, not measurements.*",
)

_metric_section(
    "Entity Extraction F1 — illustrative demo",
    build_entity_f1_demo_chart(ENTITY_F1_DEMO),
    "**Precision** = how many extracted fields were correct out of all fields "
    "returned. **Recall** = how many correct fields were found out of all that "
    "existed. **F1** = their harmonic mean: `F1 = 2 × (precision × recall) / "
    "(precision + recall)`. Scores range 0–1; higher is better. "
    "*Demo values only.*",
)

_metric_section(
    "Route Cost — illustrative demo",
    build_route_cost_demo_chart(ROUTE_COST_DEMO),
    "**Route cost** is the total weighted cost of a chosen path in a graph "
    "(for example distance in km, or distance plus traffic penalties). "
    "A lower cost means a cheaper route. *Demo values only.*",
)

_metric_section(
    "A* vs. Dijkstra — illustrative demo",
    build_astar_dijkstra_demo_chart(ASTAR_DIJKSTRA_DEMO),
    "Both algorithms find shortest paths. **Dijkstra** expands the cheapest "
    "known path to every node. A* (A-star) also uses a heuristic estimate "
    "toward the goal, so it usually explores fewer nodes while finding the "
    "same optimal route. *These are placeholder demo values — A* and Dijkstra "
    "are not implemented yet.*",
)

_metric_section(
    "Tool-Call Accuracy — illustrative demo",
    build_tool_call_demo_chart(TOOL_CALL_DEMO),
    "**Tool-call accuracy** is the share of agent tool/step calls that produced "
    "the correct action or result (for example choosing the right ambulance or "
    "filtering hospitals correctly). It checks the agent's actions, not just "
    "its text. *Demo values only.*",
)

_metric_section(
    "Processing Latency — illustrative demo",
    build_latency_demo_chart(LATENCY_DEMO),
    "**Latency** is the time a step takes. We measure it because emergency "
    "workflows are time-critical: a slow pipeline can be unsafe even when its "
    "outputs are correct. *Demo values only.*",
)

_metric_section(
    "Safety Failures — illustrative demo",
    build_safety_failures_demo_chart(SAFETY_FAILURES_DEMO),
    "**Safety failures** count unsafe behaviours (claiming a diagnosis, "
    "inventing missing information, omitting the disclaimer, or attempting a "
    "real dispatch). They must be tracked even when accuracy looks high, "
    "because one safety failure can cause harm. *Demo values only.*",
)

st.info(
    "**How real evaluation will be implemented later:** build a labelled "
    "synthetic test set, run the real pipeline on it, compute WER with a "
    "speech-metric library, compute precision/recall/F1 against gold entities, "
    "compare real A* and Dijkstra outputs, log tool calls and latency, and "
    "count safety failures automatically. None of those measurements exist yet."
)
