"""HIPAA audit logging middleware — logs every request."""

import time

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from backend.app.safety.audit_logger import log_audit_entry


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        start_time = time.time()

        # Process request
        response = await call_next(request)

        processing_time_ms = int((time.time() - start_time) * 1000)

        # Extract user info from request state if available
        user_id = getattr(request.state, "user_id", None)
        user_type = getattr(request.state, "user_type", None)
        session_id = getattr(request.state, "session_id", None)

        # Get client IP
        ip_address = request.client.host if request.client else None
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip_address = forwarded.split(",")[0].strip()

        try:
            await log_audit_entry(
                user_id=user_id,
                session_id=session_id,
                endpoint=request.url.path,
                method=request.method,
                user_type=user_type,
                ip_address=ip_address,
                processing_time_ms=processing_time_ms,
                status_code=response.status_code,
            )
        except Exception:
            # Audit logging must not break requests
            pass

        return response
