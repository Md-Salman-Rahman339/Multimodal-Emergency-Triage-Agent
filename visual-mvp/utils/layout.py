"""Reusable layout, theming, and safety-notice helpers for the Streamlit MVP.

Nothing here loads data or runs any logic. These are presentation helpers that
keep every page looking like part of the same application.
"""

from __future__ import annotations

import streamlit as st

# The exact disclaimer required by the project's safety rules.
SAFETY_NOTICE = (
    "Academic simulation only. Not a real medical triage or emergency dispatch "
    "system. All recommendations require human review."
)

_GLOBAL_CSS = """
<style>
/* Persistent academic-simulation banner */
.safety-banner {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.65rem 1rem;
    margin-bottom: 1.1rem;
    border: 1px solid rgba(250, 204, 21, 0.50);
    border-left: 4px solid #facc15;
    border-radius: 10px;
    background: rgba(250, 204, 21, 0.08);
    font-size: 0.86rem;
    line-height: 1.35;
}
.safety-badge {
    flex: 0 0 auto;
    font-size: 0.66rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    padding: 0.2rem 0.5rem;
    border-radius: 6px;
    background: #facc15;
    color: #1a1600;
    white-space: nowrap;
}
.safety-text { color: #fde68a; }

/* Page header shared by every page */
.page-header {
    padding-bottom: 0.85rem;
    margin-bottom: 0.9rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.22);
}
.page-title {
    margin: 0;
    font-size: 1.75rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: #f1f5f9;
}
.page-subtitle {
    margin: 0.35rem 0 0 0;
    font-size: 0.95rem;
    color: #94a3b8;
}

/* Placeholder card for pages not built yet */
.placeholder-card {
    border: 1px dashed rgba(148, 163, 184, 0.40);
    border-radius: 12px;
    padding: 1.15rem 1.3rem;
    background: rgba(30, 41, 59, 0.35);
}
.placeholder-title {
    font-size: 1rem;
    font-weight: 600;
    color: #cbd5e1;
    margin-bottom: 0.4rem;
}
.placeholder-body {
    font-size: 0.9rem;
    color: #94a3b8;
    line-height: 1.55;
}

/* Compact sidebar branding */
.sidebar-brand {
    padding-bottom: 0.75rem;
    margin-bottom: 0.5rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.20);
}
.sidebar-brand-title {
    font-size: 1.02rem;
    font-weight: 700;
    color: #f1f5f9;
}
.sidebar-brand-sub {
    font-size: 0.72rem;
    color: #94a3b8;
    letter-spacing: 0.04em;
    margin-top: 0.15rem;
}

/* Status badge helpers, reusable in later tasks */
.status-badge {
    display: inline-block;
    padding: 0.15rem 0.55rem;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 600;
    white-space: nowrap;
}
.status-critical {
    background: rgba(239, 68, 68, 0.18);
    color: #f87171;
    border: 1px solid rgba(239, 68, 68, 0.40);
}
.status-available {
    background: rgba(34, 197, 94, 0.16);
    color: #4ade80;
    border: 1px solid rgba(34, 197, 94, 0.40);
}
.status-pending {
    background: rgba(250, 204, 21, 0.16);
    color: #facc15;
    border: 1px solid rgba(250, 204, 21, 0.40);
}
.status-neutral {
    background: rgba(148, 163, 184, 0.16);
    color: #cbd5e1;
    border: 1px solid rgba(148, 163, 184, 0.35);
}

/* Metric cards */
.metric-card {
    border: 1px solid rgba(148, 163, 184, 0.20);
    border-left: 4px solid #3b82f6;
    border-radius: 12px;
    padding: 0.85rem 1rem;
    background: rgba(17, 26, 46, 0.85);
    min-height: 98px;
}
.metric-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94a3b8;
}
.metric-value {
    font-size: 1.9rem;
    font-weight: 700;
    line-height: 1.15;
    margin-top: 0.25rem;
    color: #f1f5f9;
}
.metric-caption {
    font-size: 0.73rem;
    color: #7c8aa0;
    margin-top: 0.3rem;
}
.metric-neutral { border-left-color: #3b82f6; }
.metric-neutral .metric-value { color: #f1f5f9; }
.metric-available { border-left-color: #22c55e; }
.metric-available .metric-value { color: #4ade80; }
.metric-warning { border-left-color: #f59e0b; }
.metric-warning .metric-value { color: #fbbf24; }
.metric-pending { border-left-color: #facc15; }
.metric-pending .metric-value { color: #facc15; }
.metric-critical { border-left-color: #ef4444; }
.metric-critical .metric-value { color: #f87171; }

/* Section heading */
.section-title {
    font-size: 1.02rem;
    font-weight: 600;
    color: #e2e8f0;
    margin: 0.1rem 0 0.45rem 0;
}

/* Empty state */
.empty-state {
    border: 1px dashed rgba(148, 163, 184, 0.35);
    border-radius: 10px;
    padding: 1.1rem 1.2rem;
    text-align: center;
    color: #94a3b8;
    font-size: 0.88rem;
    background: rgba(30, 41, 59, 0.25);
}

/* Row of status badge chips */
.badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin: 0.15rem 0 0.6rem 0;
}

/* Slightly tighter top padding for the main content */
.block-container { padding-top: 2rem !important; }
</style>
"""


def inject_global_css() -> None:
    """Inject the shared CSS once per rerun. Called from app.py."""
    st.markdown(_GLOBAL_CSS, unsafe_allow_html=True)


def render_safety_notice() -> None:
    """Render the persistent academic-simulation disclaimer."""
    st.markdown(
        '<div class="safety-banner" role="note">'
        '<span class="safety-badge">ACADEMIC SIMULATION</span>'
        f'<span class="safety-text">{SAFETY_NOTICE}</span>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str = "") -> None:
    """Render the consistent page header (title + optional subtitle)."""
    subtitle_html = (
        f'<p class="page-subtitle">{subtitle}</p>' if subtitle else ""
    )
    st.markdown(
        '<div class="page-header">'
        f'<h1 class="page-title">{title}</h1>'
        f"{subtitle_html}"
        "</div>",
        unsafe_allow_html=True,
    )


def render_placeholder(title: str, body: str) -> None:
    """Render a placeholder card for a page that will be built later."""
    st.markdown(
        '<div class="placeholder-card">'
        f'<div class="placeholder-title">{title}</div>'
        f'<div class="placeholder-body">{body}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    """Render the compact application brand at the top of the sidebar."""
    st.sidebar.markdown(
        '<div class="sidebar-brand">'
        '<div class="sidebar-brand-title">Emergency Triage Agent</div>'
        '<div class="sidebar-brand-sub">Visual MVP &middot; Academic Simulation</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def render_section_title(text: str) -> None:
    """Render a small section heading used inside pages."""
    st.markdown(f'<div class="section-title">{text}</div>', unsafe_allow_html=True)


def render_metric_card(
    label: str,
    value: int | str,
    caption: str = "",
    variant: str = "neutral",
) -> None:
    """Render a professional metric card.

    variant: neutral | available | warning | pending | critical (sets the accent).
    """
    caption_html = f'<div class="metric-caption">{caption}</div>' if caption else ""
    st.markdown(
        f'<div class="metric-card metric-{variant}">'
        f'<div class="metric-label">{label}</div>'
        f'<div class="metric-value">{value}</div>'
        f"{caption_html}"
        "</div>",
        unsafe_allow_html=True,
    )


def render_empty_state(message: str) -> None:
    """Render a friendly card shown when a dataset or filter result is empty."""
    st.markdown(f'<div class="empty-state">{message}</div>', unsafe_allow_html=True)


# Maps a status label to the badge colour class defined in the CSS above.
_BADGE_KIND: dict[str, str] = {
    "Available": "available",
    "Busy": "pending",
    "Out of Service": "critical",
    "Awaiting Human Review": "pending",
    "Awaiting Ambulance": "pending",
    "Dispatched": "neutral",
    "In Transit": "neutral",
    "Resolved": "available",
    "Pending Human Review": "pending",
    "Edits Saved": "pending",
    "Reviewed by Operator": "available",
    "Pending Review": "pending",
    "Approved": "available",
    "Rejected": "critical",
}


def status_badge_html(text: str) -> str:
    """Return the HTML for a single coloured status badge (no rendering)."""
    kind = _BADGE_KIND.get(text, "neutral")
    return f'<span class="status-badge status-{kind}">{text}</span>'


def render_status_badges(items: list[str]) -> None:
    """Render a row of coloured status badge chips (used as a legend/key)."""
    badges = "".join(status_badge_html(item) for item in items)
    st.markdown(f'<div class="badge-row">{badges}</div>', unsafe_allow_html=True)


def render_missing_fields(fields: list[str]) -> None:
    """Render yellow chips for missing fields, or a green 'None missing' chip."""
    if not fields:
        badges = '<span class="status-badge status-available">None missing</span>'
    else:
        badges = "".join(
            f'<span class="status-badge status-pending">{field}</span>'
            for field in fields
        )
    st.markdown(f'<div class="badge-row">{badges}</div>', unsafe_allow_html=True)
