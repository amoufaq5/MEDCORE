"""Per-user rate limiting via Redis."""

from fastapi import HTTPException, Request, status
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from backend.app.data.session_manager import get_rate_limit_count, increment_rate_limit

# Rate limits per user type (requests per hour)
RATE_LIMITS: dict[str, int] = {
    "patient": 20,
    "general": 20,
    "doctor": 100,
    "pharma": 50,
    "student": 30,
    "researcher": 50,
}

# Endpoints subject to rate limiting
RATE_LIMITED_PREFIXES = ("/v1/query", "/v1/pharma")


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path

        # Only rate limit specific endpoints
        if not any(path.startswith(prefix) for prefix in RATE_LIMITED_PREFIXES):
            return await call_next(request)

        # Extract user info from request state (set by auth)
        user_id = getattr(request.state, "user_id", None)
        user_type = getattr(request.state, "user_type", "general")

        if not user_id:
            return await call_next(request)

        limit = RATE_LIMITS.get(user_type, 20)
        endpoint_key = path.split("/")[2] if len(path.split("/")) > 2 else "default"

        try:
            current = await increment_rate_limit(user_id, endpoint_key)
            if current > limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Limit: {limit}/hour",
                    headers={"Retry-After": "3600"},
                )
        except HTTPException:
            raise
        except Exception:
            # If Redis is down, allow the request through
            pass

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        return response
