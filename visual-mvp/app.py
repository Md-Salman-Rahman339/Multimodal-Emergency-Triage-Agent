"""Entry point for the Multimodal Emergency Triage Agent — Visual MVP.

This file owns the application shell:
  - page configuration and theme
  - sidebar branding
  - the persistent academic-simulation notice
  - the ONE navigation system (st.navigation + st.Page)

The individual pages live in the pages/ folder and are declared below.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Make sure the visual-mvp folder is importable no matter where Streamlit is
# launched from, so "from utils..." works in app.py and in every page.
APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from utils.layout import (  # noqa: E402
    inject_global_css,
    render_safety_notice,
    render_sidebar_brand,
)

st.set_page_config(
    page_title="Multimodal Emergency Triage Agent — Visual MVP",
    page_icon=":material/local_hospital:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Shared look-and-feel (CSS from utils/layout.py).
inject_global_css()

# Compact brand block at the top of the sidebar.
render_sidebar_brand()

# The single navigation system. Using st.navigation automatically disables the
# classic pages/ auto-menu, so there is no duplicate navigation.
PAGES = [
    st.Page(
        "pages/1_Emergency_Control_Center.py",
        title="Emergency Control Center",
        icon=":material/dashboard:",
        default=True,
    ),
    st.Page(
        "pages/2_Emergency_Input.py",
        title="Emergency Input & Audio Processing",
        icon=":material/mic:",
    ),
    st.Page(
        "pages/3_Patient_Extraction.py",
        title="Patient Information Extraction",
        icon=":material/person_search:",
    ),
    st.Page(
        "pages/4_Ambulance_Routing.py",
        title="Ambulance Routing & Optimization",
        icon=":material/route:",
    ),
    st.Page(
        "pages/5_Hospital_Recommendation.py",
        title="Hospital Recommendation",
        icon=":material/local_hospital:",
    ),
    st.Page(
        "pages/6_Evaluation_Dashboard.py",
        title="AI Evaluation Dashboard",
        icon=":material/analytics:",
    ),
]

selected_page = st.navigation(PAGES)

# The safety notice is rendered before the page body, so it appears on every page.
render_safety_notice()

# Render the currently selected page script.
selected_page.run()
