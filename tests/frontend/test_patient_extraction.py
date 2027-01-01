"""Tests for patient field helpers and the Patient Extraction page."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from app.utils.fields import (
    compute_field_updates,
    extraction_metadata,
    field_form_error,
    field_form_values,
    format_symptoms,
    is_terminal_detail,
    normalize_form_update,
    patient_fields_from_detail,
    symptom_options,
)
from frontend_fakes import FakeTriageAPI
from streamlit.testing.v1 import AppTest

PAGE_PATH = (
    Path(__file__).resolve().parents[2] / "app" / "pages" / "3_Patient_Extraction.py"
)


def _detail_with_fields(fields: dict[str, object] | None = None) -> dict[str, object]:
    return {
        "case": {
            "case_id": "case-1",
            "status": "pending_review",
            "patient_fields": fields or {},
        }
    }


def test_patient_field_form_values_and_symptom_options() -> None:
    assert patient_fields_from_detail(None) == {}
    detail = _detail_with_fields(
        {
            "location_text": "Mirpur 10",
            "location_node_id": "mirpur_10",
            "reported_symptoms": ["chest_pain", "custom_symptom"],
            "age_years": None,
            "consciousness": "unknown",
            "breathing": "unexpected",
            "extraction_method": "regex",
            "confidence": 0.6,
        }
    )
    values = field_form_values(detail)
    assert values["location_text"] == "Mirpur 10"
    assert values["reported_symptoms"] == ["chest_pain", "custom_symptom"]
    assert values["age_years"] is None
    assert values["consciousness"] == "unknown"
    assert values["breathing"] == "unknown"
    options = symptom_options(["custom_symptom", "chest_pain"])
    assert options[0] == "abdominal_pain"
    assert "chest_pain" in options
    assert options[-1] == "custom_symptom"
    assert format_symptoms([]) == "Unknown"
    assert format_symptoms(None) == "Unknown"
    assert format_symptoms(["chest_pain", "bleeding"]) == "chest_pain, bleeding"


def test_extraction_metadata_is_explicitly_uncalibrated() -> None:
    metadata = extraction_metadata({"extraction_method": "hybrid", "confidence": 0.75})
    assert metadata["extraction_method"] == "hybrid"
    assert metadata["confidence"] == "0.75 (model-reported, uncalibrated)"
    unknown = extraction_metadata(None)
    assert unknown["extraction_method"] == "Unknown"
    assert unknown["confidence"] == "Unknown"


def test_field_form_validation_rejects_invalid_values() -> None:
    valid = {
        "location_text": "Mirpur 10",
        "location_node_id": "mirpur_10",
        "reported_symptoms": ["chest_pain"],
        "age_years": 45,
        "consciousness": "conscious",
        "breathing": "unknown",
    }
    assert field_form_error(valid) is None
    assert field_form_error({**valid, "location_text": "x" * 301}) is not None
    assert field_form_error({**valid, "location_node_id": "x" * 101}) is not None
    assert field_form_error({**valid, "reported_symptoms": [""]}) is not None
    assert field_form_error({**valid, "age_years": 121}) is not None
    assert field_form_error({**valid, "age_years": -1}) is not None
    assert field_form_error({**valid, "age_years": True}) is not None
    assert field_form_error({**valid, "consciousness": "asleep"}) is not None
    assert field_form_error({**valid, "breathing": "fast"}) is not None
    assert field_form_error({**valid, "age_years": None}) is None


def test_compute_field_updates_only_returns_changed_fields() -> None:
    current = {
        "location_text": "Mirpur 10",
        "location_node_id": "mirpur_10",
        "reported_symptoms": ["chest_pain"],
        "age_years": 45,
        "consciousness": "conscious",
        "breathing": "unknown",
    }
    unchanged = normalize_form_update(current)
    assert compute_field_updates(current, unchanged) == {}
    updates = compute_field_updates(
        current,
        {
            **unchanged,
            "location_text": "  ",
            "reported_symptoms": [],
            "age_years": None,
            "breathing": "difficult",
        },
    )
    assert updates == {
        "location_text": None,
        "reported_symptoms": [],
        "age_years": None,
        "breathing": "difficult",
    }
    assert "consciousness" not in updates
    assert is_terminal_detail({"case": {"status": "approved"}}) is True
    assert is_terminal_detail({"case": {"status": "pending_review"}}) is False


def test_patient_extraction_page_requires_a_selected_case() -> None:
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = FakeTriageAPI()
    app.run()
    assert not app.exception
    assert app.title[0].value == "Patient Information Extraction"
    assert any("No case selected" in item.value for item in app.info)


def test_patient_extraction_page_saves_operator_correction() -> None:
    fake = FakeTriageAPI()
    first = fake.post_text("Synthetic emergency text")
    case_id = str(first["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert any("Breathing" in item.value for item in app.warning)
    breathing_select = next(box for box in app.selectbox if box.label == "Breathing")
    breathing_select.select("normal")
    submit = next(
        button for button in app.button if button.label == "Save field corrections"
    )
    submit.click()
    app.run()
    assert not app.exception
    update_calls = [call for call in fake.calls if call[0] == "update_fields"]
    assert len(update_calls) == 1
    assert update_calls[0][1] == case_id
    assert "breathing" in update_calls[0][2]
    merged_fields = fake.cases[case_id]["case"]["patient_fields"]
    assert merged_fields["breathing"] == "normal"
    assert merged_fields["extraction_method"] == "operator"
    assert merged_fields["missing_fields"] == []
    assert any("Field corrections saved" in item.value for item in app.success)


def test_patient_extraction_page_accepts_age_for_unknown_age_case() -> None:
    fake = FakeTriageAPI()
    first = fake.post_text("Synthetic emergency text")
    case_id = str(first["case_id"])
    fields = fake.cases[case_id]["case"]["patient_fields"]
    fields.update(
        {
            "age_years": None,
            "breathing": "normal",
            "consciousness": "conscious",
        }
    )
    fields["missing_fields"] = ["age_years"]
    fake.cases[case_id]["missing_fields"] = ["age_years"]
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert any("Age" in item.value for item in app.warning)
    age_input = next(
        field for field in app.number_input if field.label == "Age (years)"
    )
    assert age_input.value is None
    age_input.set_value(52)
    submit = next(
        button for button in app.button if button.label == "Save field corrections"
    )
    submit.click()
    app.run()
    assert not app.exception
    merged_fields = fake.cases[case_id]["case"]["patient_fields"]
    assert merged_fields["age_years"] == 52
    assert merged_fields["missing_fields"] == []
    assert any("Field corrections saved" in item.value for item in app.success)
    assert not any("Missing fields: Age" in item.value for item in app.warning)


def test_patient_extraction_page_rejects_invalid_form_without_api_call() -> None:
    fake = FakeTriageAPI()
    first = fake.post_text("Synthetic emergency text")
    case_id = str(first["case_id"])
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    location_input = next(
        field for field in app.text_input if field.label == "Location text"
    )
    location_input.input("x" * 301)
    submit = next(
        button for button in app.button if button.label == "Save field corrections"
    )
    submit.click()
    app.run()
    assert not app.exception
    assert any("300 characters or fewer" in item.value for item in app.error)
    assert not any(call[0] == "update_fields" for call in fake.calls)


def test_patient_extraction_page_terminal_case_is_read_only() -> None:
    fake = FakeTriageAPI()
    first = fake.post_text("Synthetic emergency text")
    case_id = str(first["case_id"])
    fake.approve(case_id, "reviewer-1", "Approved")
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = fake
    app.session_state["current_case_id"] = case_id
    app.run()
    assert not app.exception
    assert any("Read-only case" in item.value for item in app.info)
    assert not any(button.label == "Save field corrections" for button in app.button)
    assert not any(call[0] == "update_fields" for call in fake.calls)


def test_patient_extraction_page_handles_missing_case() -> None:
    app = AppTest.from_file(str(PAGE_PATH), default_timeout=20)
    app.session_state["api_client"] = FakeTriageAPI()
    app.session_state["current_case_id"] = "missing-case"
    app.run()
    assert not app.exception
    assert any("Selected case not found" in item.value for item in app.info)
