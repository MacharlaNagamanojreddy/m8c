"""Fixed-window rate limiter for sensitive endpoints (login, register).

In-process for now: correct for a single backend instance. When background workers and
multiple replicas arrive, the same interface moves to Redis (INCR + EXPIRE).
"""

import math
import threading
import time
from dataclasses import dataclass, field

from fastapi import Request

from app.core.errors import AppError


@dataclass
class RateLimiter:
    limit: int
    window_seconds: int
    _hits: dict[str, tuple[float, int]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def hit(self, key: str) -> None:
        """Count one attempt for ``key``; raise 429 once the window's limit is exceeded."""
        now = time.monotonic()
        with self._lock:
            started, count = self._hits.get(key, (now, 0))
            if now - started >= self.window_seconds:
                started, count = now, 0
            count += 1
            self._hits[key] = (started, count)
            if len(self._hits) > 10_000:  # bound memory: drop expired windows
                self._hits = {
                    k: v for k, v in self._hits.items() if now - v[0] < self.window_seconds
                }
        if count > self.limit:
            retry_after = math.ceil(self.window_seconds - (now - started))
            raise AppError(
                "Too many attempts. Try again later.",
                status_code=429,
                code="rate_limited",
                details={"retry_after_seconds": retry_after},
                headers={"Retry-After": str(retry_after)},
            )

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


def client_key(request: Request, *parts: str) -> str:
    host = request.client.host if request.client else "unknown"
    return "|".join((host, *parts))


login_limiter = RateLimiter(limit=10, window_seconds=300)
register_limiter = RateLimiter(limit=5, window_seconds=3600)
forgot_limiter = RateLimiter(limit=5, window_seconds=900)  # per client
mailbox_limiter = RateLimiter(limit=3, window_seconds=3600)  # per address: no mail bombing
link_limiter = RateLimiter(limit=20, window_seconds=900)  # reset and verify attempts
plan_limiter = RateLimiter(limit=20, window_seconds=3600)  # each plan is a paid model call
execute_limiter = RateLimiter(limit=60, window_seconds=3600)  # runs call models and tools
