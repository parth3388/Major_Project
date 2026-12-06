"""Small in-memory sliding-window rate limiter.

Per-process only. If you run several workers/instances, put a shared limiter
(e.g. Redis, or your reverse proxy) in front instead.
"""
import threading
import time
from collections import defaultdict, deque

from fastapi import Request

from backend.core.config import get_settings
from backend.core.errors import AppError


class TooManyRequestsError(AppError):
    status_code = 429
    code = "rate_limited"


_hits: dict[str, deque] = defaultdict(deque)
_lock = threading.Lock()


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def rate_limit(name: str, limit_attr: str, window_attr: str):
    """FastAPI dependency factory. Limits read from settings at request time."""

    def dependency(request: Request) -> None:
        s = get_settings()
        if not s.rate_limit_enabled:
            return
        limit, window = getattr(s, limit_attr), getattr(s, window_attr)
        client = request.client.host if request.client else "unknown"
        key = f"{name}:{client}"
        now = time.monotonic()
        with _lock:
            hits = _hits[key]
            while hits and now - hits[0] > window:
                hits.popleft()
            if len(hits) >= limit:
                raise TooManyRequestsError("Too many requests. Please wait a moment and try again.")
            hits.append(now)

    return dependency


auth_limiter = rate_limit("auth", "auth_rate_limit", "auth_rate_window")
predict_limiter = rate_limit("predict", "predict_rate_limit", "predict_rate_window")
