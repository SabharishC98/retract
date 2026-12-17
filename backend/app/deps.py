from collections import defaultdict, deque
import time
from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session
from app.config import Settings, get_settings
from app.db import get_db
from app.errors import RateLimitError, UnauthorizedError
from app.llm.client import LLMClient, get_llm_client
from app.memory.base import MemoryStore
from app.memory.hindsight import get_memory_store

_RATE_LIMIT_BUCKETS: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def clear_rate_limits() -> None:
    """Clear in-memory rate limit windows (used by tests)."""
    _RATE_LIMIT_BUCKETS.clear()


def rate_limit(bucket: str, max_requests: int, window_seconds: int = 60):
    """Lightweight per-IP sliding-window rate limiter for quota-sensitive endpoints."""

    def _dependency(request: Request) -> None:
        forwarded = request.headers.get("x-forwarded-for", "")
        client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_ip)
        q = _RATE_LIMIT_BUCKETS[key]
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= max_requests:
            raise RateLimitError(f"Rate limit exceeded for {bucket}. Please wait and retry.")
        q.append(now)

    return _dependency


def require_app_key(
    x_app_key: str | None = Header(default=None, alias="X-App-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    if not x_app_key or x_app_key != settings.app_key:
        raise UnauthorizedError("Invalid or missing X-App-Key")


def require_admin_key(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    if not x_admin_key or x_admin_key != settings.admin_key:
        raise UnauthorizedError("Invalid or missing X-Admin-Key")


def get_memory() -> MemoryStore:
    return get_memory_store()


def get_llm() -> LLMClient:
    return get_llm_client()


DbDep = Session
