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
