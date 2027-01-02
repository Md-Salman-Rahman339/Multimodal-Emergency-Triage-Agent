"""End-to-end Streamlit shell/flow tests and frontend safety invariants."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "app"
APP_ENTRY = APP_DIR / "app.py"
PAGE_FILES = (
    APP_DIR / "pages" / "1_Emergency_Control_Center.py",
    APP_DIR / "pages" / "2_Emergency_Input.py",
    APP_DIR / "pages" / "3_Patient_Extraction.py",
    APP_DIR / "pages" / "4_Ambulance_Routing.py",
    APP_DIR / "pages" / "5_Hospital_Recommendation.py",
    APP_DIR / "pages" / "6_Evaluation_Dashboard.py",
)
FORBIDDEN_PATTERNS = (
    r"\bsubprocess\b",
    r"\bos\.system\b",
    r"\bos\.popen\b",
    r"\beval\s*\(",
    r"\bexec\s*\(",
    r"\bcompile\s*\(",
    r"shell\s*=\s*True",
    r"\bsqlite3\b",
    r"^\s*(?:from|import)\s+triage\b",
    r"^\s*(?:from|import)\s+requests\b",
    r"\bread_csv\b",
    r"\bvisual-mvp\b",
    r"unsafe_allow_html\s*=\s*True",
)
ALLOWED_URLS = {"http://127.0.0.1:8000"}


def _all_app_source_files() -> list[Path]:
    return sorted(APP_DIR.rglob("*.py"))


def test_all_six_streamlit_pages_exist_and_have_unique_names() -> None:
    assert [path.name for path in PAGE_FILES] == [
        "1_Emergency_Control_Center.py",
        "2_Emergency_Input.py",
        "3_Patient_Extraction.py",
        "4_Ambulance_Routing.py",
        "5_Hospital_Recommendation.py",
        "6_Evaluation_Dashboard.py",
    ]
    for page in PAGE_FILES:
        assert page.is_file()
        source = page.read_text(encoding="utf-8")
        assert "def main()" in source
        assert "main()" in source


def test_frontend_entry_points_prioritize_repo_root_for_app_package_imports() -> None:
    for entry in (APP_ENTRY, *PAGE_FILES):
        source = entry.read_text(encoding="utf-8")
        assert "sys.path.remove" in source
        assert "sys.path.insert(0, " in source
        assert 'del sys.modules["app"]' in source


def test_frontend_code_has_no_forbidden_execution_or_backend_imports() -> None:
    for path in _all_app_source_files():
        source = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_PATTERNS:
            assert re.search(pattern, source, flags=re.MULTILINE) is None, (
                f"{path} matched forbidden pattern {pattern!r}"
            )


def test_frontend_code_contains_only_the_configured_local_api_url() -> None:
    urls: set[str] = set()
    for path in _all_app_source_files():
        source = path.read_text(encoding="utf-8")
        urls.update(re.findall(r"https?://[^\s\"')]+", source))
    assert urls <= ALLOWED_URLS


def test_frontend_never_fabricates_evaluation_numbers_or_reads_demo_data() -> None:
    evaluation_source = PAGE_FILES[-1].read_text(encoding="utf-8")
    evaluation_utils = (APP_DIR / "utils" / "evaluation_views.py").read_text(
        encoding="utf-8"
    )
    combined = evaluation_source + evaluation_utils
    assert "No illustrative or demo metrics are shown" in combined
    assert "Not yet measured" in combined


def test_frontend_ui_does_not_render_removed_safety_banner_text() -> None:
    removed_phrases = (
        "Academic simulation only. Synthetic data. Not for real emergencies. "
        "Human review required.",
        "Academic simulation only",
        "Academic simulation dashboard",
        "Synthetic data only",
        "Not for real emergencies",
        "Human review required",
    )
    for path in _all_app_source_files():
        source = path.read_text(encoding="utf-8")
        for phrase in removed_phrases:
            assert phrase not in source, f"{path} contains removed UI text {phrase!r}"


def test_app_shell_renders_default_page_without_safety_banner() -> None:
    fake = FakeTriageAPI()
    app = AppTest.from_file(str(APP_ENTRY), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    assert not app.exception
    assert not any(
        "Academic simulation only. Synthetic data. Not for real emergencies."
        in item.value
        for item in app.warning
    )
    assert app.title[0].value == "Emergency Control Center"
    assert any(call[0] == "list_ambulances" for call in fake.calls)


def test_app_shell_reports_invalid_configuration_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("API_BASE_URL", "ftp://invalid-host")
    app = AppTest.from_file(str(APP_ENTRY), default_timeout=20)
    app.session_state["api_client"] = FakeTriageAPI()
    app.run()
    assert not app.exception
    assert any("Frontend configuration error" in item.value for item in app.error)


def test_full_ui_flow_intake_edit_and_approve() -> None:
    fake = FakeTriageAPI()

    intake = AppTest.from_file(str(PAGE_FILES[1]), default_timeout=20)
    intake.session_state["api_client"] = fake
    intake.run()
    intake.text_area[0].input("Synthetic end-to-end flow text").run()
    intake.button[0].click()
    intake.run()
    case_id = intake.session_state["current_case_id"]
    assert isinstance(case_id, str) and case_id

    extraction = AppTest.from_file(str(PAGE_FILES[2]), default_timeout=20)
    extraction.session_state["api_client"] = fake
    extraction.session_state["current_case_id"] = case_id
    extraction.run()
    breathing = next(box for box in extraction.selectbox if box.label == "Breathing")
    breathing.select("normal")
    submit = next(
        button
        for button in extraction.button
        if button.label == "Save field corrections"
    )
    submit.click()
    extraction.run()
    assert not extraction.exception
    assert fake.cases[case_id]["case"]["patient_fields"]["breathing"] == "normal"

    hospital = AppTest.from_file(str(PAGE_FILES[4]), default_timeout=20)
    hospital.session_state["api_client"] = fake
    hospital.session_state["current_case_id"] = case_id
    hospital.run()
    approve = next(
        button for button in hospital.button if button.label == "Approve recommendation"
    )
    approve.click()
    hospital.run()
    assert not hospital.exception
    assert fake.cases[case_id]["case"]["status"] == "approved"
    assert any("Read-only case" in item.value for item in hospital.info)

    control_center = AppTest.from_file(str(PAGE_FILES[0]), default_timeout=20)
    control_center.session_state["api_client"] = fake
    control_center.session_state["current_case_id"] = case_id
    control_center.run()
    assert not control_center.exception
    assert any("Approved" in markdown.value for markdown in control_center.markdown)


def test_session_never_stores_secrets_or_api_keys() -> None:
    fake = FakeTriageAPI()
    app = AppTest.from_file(str(APP_ENTRY), default_timeout=20)
    app.session_state["api_client"] = fake
    app.run()
    assert not app.exception
    assert app.session_state["operator_id"] == "operator"
    assert app.session_state["current_case_id"] is None
    for path in _all_app_source_files():
        source = path.read_text(encoding="utf-8")
        assert (
            re.search(
                r"st\.session_state\[[^\]]*(?:secret|password|api_key|token)",
                source,
                flags=re.IGNORECASE,
            )
            is None
        )
        assert (
            re.search(
                r"session_state\[[^\]]*LLM_API_KEY",
                source,
                flags=re.IGNORECASE,
            )
            is None
        )


def test_frontend_static_imports_are_presentation_only() -> None:
    imports: set[str] = set()
    for path in _all_app_source_files():
        source = path.read_text(encoding="utf-8")
        imports.update(
            re.findall(
                r"^\s*(?:from|import)\s+([a-zA-Z_][\w.]*)",
                source,
                flags=re.MULTILINE,
            )
        )
    allowed_third_party = {"streamlit", "plotly", "pandas", "httpx"}
    standard_prefixes = {
        "__future__",
        "collections",
        "contextlib",
        "dataclasses",
        "datetime",
        "json",
        "math",
        "os",
        "pathlib",
        "sys",
        "typing",
        "urllib",
    }
    for module in imports:
        if module.startswith("app"):
            continue
        root_module = module.split(".")[0]
        assert root_module in allowed_third_party | standard_prefixes, module
