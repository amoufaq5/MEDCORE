"""Pydantic schemas for audit log entries."""

from datetime import datetime

from pydantic import BaseModel


class AuditEntry(BaseModel):
    """Schema for creating an audit log entry."""

    user_id: str | None = None
    session_id: str | None = None
    endpoint: str
    method: str
    user_type: str | None = None
    domain: str | None = None
    query_hash: str | None = None
    response_id: str | None = None
    confidence_score: float | None = None
    escalation_triggered: bool | None = None
    safety_modified: bool | None = None
    ip_address: str | None = None
    processing_time_ms: int | None = None
    status_code: int | None = None
    timestamp: datetime | None = None
