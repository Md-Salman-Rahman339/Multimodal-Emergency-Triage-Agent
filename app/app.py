"""Streamlit entry point for the full-system emergency triage dashboard.

This shell configures the page, validates frontend environment settings, owns
the single navigation system for the six pages, renders the persistent
academic-simulation banner, and runs the selected page. It performs no direct
database or model access.
"""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
for _path in (APP_DIR, ROOT_DIR):
    while str(_path) in sys.path:
        sys.path.remove(str(_path))
    sys.path.insert(0, str(_path))
_existing_app_module = sys.modules.get("app")
if _existing_app_module is not None and not hasattr(_existing_app_module, "__path__"):
    del sys.modules["app"]

import streamlit as st  # noqa: E402

from app.components.banner import render_safety_banner  # noqa: E402
from app.config import FrontendConfigError  # noqa: E402
from app.utils.runtime import get_frontend_config  # noqa: E402
from app.utils.session import (  # noqa: E402
    get_operator_id,
    initialize_session_state,
    set_operator_id,
)


def _query_case_id() -> str | None:
    raw = st.query_params.get("case_id")
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    return None


def _render_sidebar(api_base_url: str) -> None:
    st.sidebar.title("Emergency Triage")
    st.sidebar.caption("Academic simulation dashboard (Member 4 frontend)")
    operator_id = st.sidebar.text_input(
        "Operator ID",
        value=get_operator_id(st.session_state),
        help="Used for audit events and as the default human reviewer.",
    )
    set_operator_id(st.session_state, operator_id)
    st.sidebar.divider()
    st.sidebar.caption(f"Backend API: {api_base_url}")
    st.sidebar.caption(
        "Synthetic data only. No real dispatch, diagnosis, or patient data."
    )


def main() -> None:
    st.set_page_config(
        page_title="Multimodal Emergency Triage Dashboard",
        page_icon=":material/local_hospital:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    try:
        config = get_frontend_config()
    except FrontendConfigError as exc:
        st.error(f"Frontend configuration error: {exc}")
        st.stop()
        return
    initialize_session_state(
        st.session_state,
        query_case_id=_query_case_id(),
    )
    _render_sidebar(config.api_base_url)
    pages = [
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
    selected_page = st.navigation(pages)
    render_safety_banner()
    selected_page.run()


main()
