"""Redis session and rate limit management."""

import json
from datetime import datetime
from typing import Any

from backend.app.data.database import get_redis

SESSION_TTL = 86400  # 24 hours
RATE_LIMIT_WINDOW = 3600  # 1 hour


async def get_session_state(session_id: str) -> dict[str, Any] | None:
    """Load session state from Redis."""
    redis = get_redis()
    data = await redis.get(f"session:{session_id}:state")
    if data:
        return json.loads(data)
    return None


async def set_session_state(session_id: str, state: dict[str, Any]) -> None:
    """Save session state to Redis with TTL."""
    redis = get_redis()
    state["updated_at"] = datetime.utcnow().isoformat()
    await redis.setex(f"session:{session_id}:state", SESSION_TTL, json.dumps(state, default=str))


async def delete_session(session_id: str) -> None:
    """Delete session state from Redis."""
    redis = get_redis()
    await redis.delete(f"session:{session_id}:state")


async def append_to_history(session_id: str, role: str, content: str) -> list[dict[str, str]]:
    """Append a message to session conversation history."""
    state = await get_session_state(session_id) or {"messages": [], "created_at": datetime.utcnow().isoformat()}
    state.setdefault("messages", []).append({"role": role, "content": content})
    # Keep last 20 messages for context window management
    if len(state["messages"]) > 20:
        state["messages"] = state["messages"][-20:]
    await set_session_state(session_id, state)
    return state["messages"]


async def get_conversation_history(session_id: str) -> list[dict[str, str]]:
    """Get conversation history for a session."""
    state = await get_session_state(session_id)
    if state:
        return state.get("messages", [])
    return []


async def increment_rate_limit(user_id: str, endpoint: str) -> int:
    """Increment rate limit counter. Returns current count."""
    redis = get_redis()
    key = f"ratelimit:{user_id}:{endpoint}:{_current_window()}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, RATE_LIMIT_WINDOW)
    return count


async def get_rate_limit_count(user_id: str, endpoint: str) -> int:
    """Get current rate limit count."""
    redis = get_redis()
    key = f"ratelimit:{user_id}:{endpoint}:{_current_window()}"
    count = await redis.get(key)
    return int(count) if count else 0


def _current_window() -> int:
    """Get current rate limit window identifier."""
    return int(datetime.utcnow().timestamp()) // RATE_LIMIT_WINDOW


async def store_refresh_token(user_id: str, token: str, ttl: int = 604800) -> None:
    """Store refresh token in Redis (7 day TTL)."""
    redis = get_redis()
    await redis.setex(f"refresh:{user_id}:{token}", ttl, "valid")


async def validate_refresh_token(user_id: str, token: str) -> bool:
    """Check if refresh token is valid."""
    redis = get_redis()
    result = await redis.get(f"refresh:{user_id}:{token}")
    return result == "valid"


async def invalidate_refresh_token(user_id: str, token: str) -> None:
    """Invalidate a refresh token."""
    redis = get_redis()
    await redis.delete(f"refresh:{user_id}:{token}")
