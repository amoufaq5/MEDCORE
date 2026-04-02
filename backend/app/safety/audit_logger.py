"""HIPAA-compliant audit trail logger."""

import hashlib
from typing import Any

import structlog

from backend.app.data.database import get_db_context
from backend.app.data.models.patient import AuditLog

logger = structlog.get_logger(__name__)


async def log_audit_entry(
    endpoint: str,
    method: str,
    user_id: str | None = None,
    session_id: str | None = None,
    user_type: str | None = None,
    domain: str | None = None,
    query_hash: str | None = None,
    response_id: str | None = None,
    confidence_score: float | None = None,
    escalation_triggered: bool | None = None,
    safety_modified: bool | None = None,
    ip_address: str | None = None,
    processing_time_ms: int | None = None,
    status_code: int | None = None,
) -> None:
    """Write an audit log entry to PostgreSQL. Non-blocking — failures are logged but don't propagate."""
    try:
        async with get_db_context() as db:
            entry = AuditLog(
                user_id=user_id,
                session_id=session_id,
                endpoint=endpoint,
                method=method,
                user_type=user_type,
                domain=domain,
                query_hash=query_hash,
                response_id=response_id,
                confidence_score=confidence_score,
                escalation_triggered=escalation_triggered,
                safety_modified=safety_modified,
                ip_address=ip_address,
                processing_time_ms=processing_time_ms,
                status_code=status_code,
            )
            db.add(entry)
    except Exception as e:
        logger.error("audit_log_failed", error=str(e), endpoint=endpoint, method=method)


def hash_query(query: str) -> str:
    """SHA-256 hash of a query string — never store raw PHI queries."""
    return hashlib.sha256(query.encode("utf-8")).hexdigest()


async def log_inference_audit(
    user_id: str,
    session_id: str,
    user_type: str,
    query: str,
    response_id: str,
    domain: str,
    confidence: float,
    escalation_triggered: bool,
    safety_modified: bool,
    ip_address: str | None,
    processing_time_ms: int,
) -> None:
    """Log a complete inference request audit entry."""
    await log_audit_entry(
        endpoint="/v1/query",
        method="POST",
        user_id=user_id,
        session_id=session_id,
        user_type=user_type,
        domain=domain,
        query_hash=hash_query(query),
        response_id=response_id,
        confidence_score=confidence,
        escalation_triggered=escalation_triggered,
        safety_modified=safety_modified,
        ip_address=ip_address,
        processing_time_ms=processing_time_ms,
        status_code=200,
    )
