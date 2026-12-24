"""Audit log query route."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from triage.api.deps import get_audit_repository
from triage.api.schemas import AuditLogListResponse
from triage.storage.audit import SQLiteAuditRepository

router = APIRouter()


@router.get("/audit-logs", response_model=AuditLogListResponse)
def list_audit_logs(
    audit: Annotated[SQLiteAuditRepository, Depends(get_audit_repository)],
    case_id: Annotated[str | None, Query(min_length=1)] = None,
    event_type: Annotated[str | None, Query(min_length=1)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> AuditLogListResponse:
    """Query ordered audit events with filters and bounded limit."""
    return AuditLogListResponse(
        events=audit.list_events(
            case_id=case_id,
            event_type=event_type,
            limit=limit,
        )
    )


__all__ = ["router"]
