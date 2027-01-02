"""Human review controls for the hospital recommendation workflow.

Only the backend review endpoints may approve or reject a case. The UI disables
all review actions for terminal or non-reviewable cases and renders read-only
decisions after a human review has been recorded.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.components.banner import (
    loading_state,
    render_api_error,
    render_read_only_notice,
)
from app.utils.clients import APIError, TriageAPI
from app.utils.constants import TERMINAL_CASE_STATUSES
from app.utils.formatting import (
    display_unknown,
    format_case_status,
    format_timestamp,
)


def _case_dict(case_detail: dict[str, Any]) -> dict[str, Any]:
    case = case_detail.get("case")
    return case if isinstance(case, dict) else {}


def case_status(case_detail: dict[str, Any]) -> str | None:
    """Return the case status string from a case-detail payload."""
    status = _case_dict(case_detail).get("status")
    return status if isinstance(status, str) and status.strip() else None


def is_terminal_case(case_detail: dict[str, Any]) -> bool:
    """Whether the case is in a terminal state and must be read-only."""
    return case_status(case_detail) in TERMINAL_CASE_STATUSES


def review_unavailable_reason(case_detail: dict[str, Any]) -> str | None:
    """Return why review is unavailable, or ``None`` when review is allowed."""
    status = case_status(case_detail)
    if status in TERMINAL_CASE_STATUSES:
        return "The case is in a terminal state and is read-only."
    if status != "pending_review":
        return "Only cases in pending_review can be approved or rejected."
    if case_detail.get("review") is not None:
        return "A human review decision is already recorded for this case."
    recommendation = case_detail.get("recommendation")
    if not isinstance(recommendation, dict):
        return "No recommendation is available to review for this case."
    if recommendation.get("status") != "pending_review":
        return "The stored recommendation is not pending review."
    return None


def can_review_case(case_detail: dict[str, Any]) -> bool:
    """Whether the UI may offer approve/reject actions for this case."""
    return review_unavailable_reason(case_detail) is None


def submit_review(
    api: TriageAPI,
    *,
    case_id: str,
    action: str,
    reviewer: str,
    notes: str | None = None,
) -> dict[str, Any]:
    """Call the backend approve/reject endpoint after minimal local checks."""
    cleaned_reviewer = reviewer.strip() if isinstance(reviewer, str) else ""
    if not cleaned_reviewer:
        raise ValueError("Reviewer is required.")
    cleaned_notes = notes.strip() if isinstance(notes, str) else ""
    note_value = cleaned_notes or None
    if action == "approve":
        return api.approve(case_id, cleaned_reviewer, note_value)
    if action == "reject":
        return api.reject(case_id, cleaned_reviewer, note_value)
    raise ValueError(f"Unsupported review action: {action}")


def render_review_status(case_detail: dict[str, Any]) -> None:
    """Render an existing human review decision, if recorded."""
    review = case_detail.get("review")
    if not isinstance(review, dict):
        return
    decision = display_unknown(review.get("decision"))
    reviewer = display_unknown(review.get("reviewer"))
    notes = display_unknown(review.get("notes"))
    decided_at = format_timestamp(review.get("decided_at"))
    st.markdown(
        f"**Human review decision:** {decision}  \n"
        f"**Reviewer:** {reviewer}  \n"
        f"**Notes:** {notes}  \n"
        f"**Decided at:** {decided_at}"
    )


def render_review_controls(
    case_detail: dict[str, Any],
    api: TriageAPI,
    *,
    operator_id: str,
) -> dict[str, Any] | None:
    """Render the approve/reject form and call the review endpoint on submit."""
    render_review_status(case_detail)
    status = case_status(case_detail)
    if is_terminal_case(case_detail):
        render_read_only_notice(format_case_status(status))
        return None
    unavailable_reason = review_unavailable_reason(case_detail)
    if unavailable_reason is not None:
        st.info(unavailable_reason)
        return None
    case_id = _case_dict(case_detail).get("case_id")
    if not isinstance(case_id, str) or not case_id:
        st.error("Case identifier is missing from the case detail response.")
        return None

    with st.form("human_review_form", clear_on_submit=False):
        reviewer = st.text_input(
            "Reviewer",
            value=operator_id,
            help="Required human reviewer identifier.",
        )
        notes = st.text_area(
            "Reviewer notes (optional)",
            help="Optional rationale recorded with the review decision.",
        )
        approve_column, reject_column = st.columns(2)
        approve_clicked = approve_column.form_submit_button(
            "Approve recommendation",
            type="primary",
        )
        reject_clicked = reject_column.form_submit_button("Reject recommendation")

    if not (approve_clicked or reject_clicked):
        return None
    action = "approve" if approve_clicked else "reject"
    try:
        with loading_state("Recording human review decision..."):
            result = submit_review(
                api,
                case_id=case_id,
                action=action,
                reviewer=reviewer,
                notes=notes,
            )
    except ValueError as exc:
        st.error(str(exc))
        return None
    except APIError as error:
        render_api_error(error)
        if error.is_conflict:
            st.info(
                "The case state changed or already has a review decision. "
                "Refresh this page to see the current status."
            )
        return None
    st.success(
        "Human review recorded. Updated status: "
        f"{format_case_status(result.get('status'))}"
    )
    st.rerun()
    return result


__all__ = [
    "can_review_case",
    "case_status",
    "is_terminal_case",
    "render_review_controls",
    "render_review_status",
    "review_unavailable_reason",
    "submit_review",
]
