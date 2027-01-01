"""Patient Information Extraction review and correction page."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
while str(ROOT_DIR) in sys.path:
    sys.path.remove(str(ROOT_DIR))
sys.path.insert(0, str(ROOT_DIR))
_existing_app_module = sys.modules.get("app")
if _existing_app_module is not None and not hasattr(_existing_app_module, "__path__"):
    del sys.modules["app"]

import streamlit as st  # noqa: E402
from app.components.banner import (  # noqa: E402
    loading_state,
    render_api_error,
    render_empty_state,
    render_page_header,
    render_read_only_notice,
)
from app.components.cards import (  # noqa: E402
    render_flags,
    render_key_value,
    render_missing_fields,
    render_status_badge,
)
from app.utils.clients import APIError  # noqa: E402
from app.utils.constants import (  # noqa: E402
    BREATHING_LABELS,
    BREATHING_VALUES,
    CONSCIOUSNESS_LABELS,
    CONSCIOUSNESS_VALUES,
)
from app.utils.fields import (  # noqa: E402
    compute_field_updates,
    extraction_metadata,
    field_form_error,
    field_form_values,
    format_symptoms,
    is_terminal_detail,
    patient_fields_from_detail,
    symptom_options,
)
from app.utils.formatting import (  # noqa: E402
    display_unknown,
    format_breathing,
    format_case_status,
    format_consciousness,
)
from app.utils.page_context import (  # noqa: E402
    apply_case_result,
    current_operator_id,
    initialize_page_context,
    selected_case_id,
    sync_case_detail,
)
from app.utils.runtime import get_api_client  # noqa: E402
from app.utils.session import (  # noqa: E402
    clear_current_case,
    set_operator_id,
)


def _render_read_only_fields(fields: dict[str, object]) -> None:
    render_key_value("Location text", fields.get("location_text"))
    render_key_value("Location node ID", fields.get("location_node_id"))
    render_key_value(
        "Reported symptoms", format_symptoms(fields.get("reported_symptoms"))
    )
    render_key_value("Age (years)", fields.get("age_years"))
    render_key_value(
        "Consciousness",
        format_consciousness(fields.get("consciousness")),
    )
    render_key_value("Breathing", format_breathing(fields.get("breathing")))


def main() -> None:
    initialize_page_context()
    render_page_header(
        "Patient Information Extraction",
        "Review structured fields extracted by the backend. Unknown values stay "
        "unknown unless a human operator explicitly corrects them.",
    )
    case_id = selected_case_id()
    if not case_id:
        render_empty_state(
            "No case selected",
            "Create a case on Emergency Input or Audio Processing, then return "
            "here to review and correct extracted fields.",
        )
        return
    api = get_api_client()
    operator_id = current_operator_id()
    try:
        with loading_state("Loading case detail from the backend..."):
            case_detail = api.get_case(case_id)
    except APIError as error:
        if error.status_code == 404:
            render_empty_state(
                "Selected case not found",
                f"Case '{case_id}' was not found in the backend. Create a new "
                "case on Emergency Input and Audio Processing.",
            )
            clear_current_case(st.session_state)
            st.query_params.clear()
        else:
            render_api_error(error)
        return
    sync_case_detail(case_detail)
    case_block = case_detail.get("case")
    if not isinstance(case_block, dict):
        render_empty_state(
            "Case detail unavailable",
            "The backend response did not include a case record.",
        )
        return
    fields = patient_fields_from_detail(case_detail)
    status = case_block.get("status")
    render_status_badge("Case status", status)
    detail_columns = st.columns(3)
    with detail_columns[0]:
        render_key_value("Case ID", case_block.get("case_id"))
    with detail_columns[1]:
        metadata = extraction_metadata(fields)
        render_key_value("Extraction method", metadata["extraction_method"])
    with detail_columns[2]:
        render_key_value("Confidence", metadata["confidence"])
    st.caption(
        "Confidence values are model-reported and uncalibrated; they are not "
        "clinical probabilities."
    )
    render_missing_fields(
        case_detail.get("missing_fields", fields.get("missing_fields", []))
    )
    render_flags(case_detail.get("flags"))

    if is_terminal_detail(case_detail):
        render_read_only_notice(format_case_status(status))
        _render_read_only_fields(fields)
        return

    initial = field_form_values(case_detail)
    current_symptoms = list(initial["reported_symptoms"])
    options = symptom_options(current_symptoms)
    with st.form("patient_fields_form", clear_on_submit=False):
        location_text = st.text_input(
            "Location text",
            value=str(initial["location_text"]),
            help="Free-text location reported in the emergency description.",
        )
        location_node_id = st.text_input(
            "Location node ID",
            value=str(initial["location_node_id"]),
            help=(
                "Synthetic road-graph node ID. The backend validates values; "
                "leave blank if unknown."
            ),
        )
        reported_symptoms = st.multiselect(
            "Reported symptoms",
            options=options,
            default=current_symptoms,
            help="Choose reported symptoms from the supported vocabulary.",
        )
        age_unknown = st.checkbox(
            "Age unknown (preserve unknown; do not guess)",
            value=bool(initial["age_unknown"]),
            help="When checked, age is submitted as null/unknown.",
        )
        age_years = st.number_input(
            "Age (years)",
            min_value=0,
            max_value=120,
            step=1,
            value=int(initial["age_years"]) if initial["age_years"] is not None else 0,
            help="Required only when Age unknown is unchecked. Ignored otherwise.",
        )
        consciousness = st.selectbox(
            "Consciousness",
            options=list(CONSCIOUSNESS_VALUES),
            index=list(CONSCIOUSNESS_VALUES).index(str(initial["consciousness"])),
            format_func=lambda value: CONSCIOUSNESS_LABELS.get(value, value),
        )
        breathing = st.selectbox(
            "Breathing",
            options=list(BREATHING_VALUES),
            index=list(BREATHING_VALUES).index(str(initial["breathing"])),
            format_func=lambda value: BREATHING_LABELS.get(value, value),
        )
        operator_input = st.text_input(
            "Operator ID",
            value=operator_id,
            help="Recorded as the actor on the audit event for this correction.",
        )
        submitted = st.form_submit_button("Save field corrections", type="primary")

    if submitted:
        form_values = {
            "location_text": location_text,
            "location_node_id": location_node_id,
            "reported_symptoms": list(reported_symptoms),
            "age_years": None if age_unknown else int(age_years),
            "consciousness": consciousness,
            "breathing": breathing,
        }
        form_error = field_form_error(form_values)
        if form_error is not None:
            st.error(form_error)
        else:
            updates = compute_field_updates(fields, form_values)
            if not updates:
                st.info("No field changes to save.")
            else:
                effective_operator = operator_id
                if isinstance(operator_input, str) and operator_input.strip():
                    effective_operator = set_operator_id(
                        st.session_state,
                        operator_input,
                    )
                try:
                    with loading_state(
                        "Saving field corrections and recomputing recommendation..."
                    ):
                        result = api.update_fields(
                            case_id,
                            updates,
                            effective_operator,
                        )
                except APIError as error:
                    render_api_error(error)
                else:
                    apply_case_result(result)
                    st.success(
                        "Field corrections saved; the backend recomputed the "
                        "recommendation and recorded an audit event."
                    )
                    render_key_value(
                        "Updated case status",
                        format_case_status(result.get("status")),
                    )
                    render_missing_fields(result.get("missing_fields"))
                    render_flags(result.get("flags"))
                    st.caption(f"Saved fields: {', '.join(sorted(updates))}.")
                    st.caption(
                        "Location value: "
                        + display_unknown(
                            result.get("patient_fields", {}).get("location_text")
                            if isinstance(result.get("patient_fields"), dict)
                            else None
                        )
                    )


main()
