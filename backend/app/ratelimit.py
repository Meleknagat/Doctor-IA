"""Small in-process sliding-window rate limiter. Replace with Redis for multi-instance deployments."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, limit: int, window_s: float = 60.0) -> bool:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > window_s:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def reset(self) -> None:
        self._hits.clear()


limiter = RateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, general_limit: int, auth_limit: int) -> None:
        super().__init__(app)
        self.general_limit = general_limit
        self.auth_limit = auth_limit

    async def dispatch(self, request: Request, call_next):
        ip = request.client.host if request.client else "unknown"
        path = request.url.path
        if path.startswith("/api/auth/login") or path.startswith("/api/auth/register"):
            if not limiter.allow(f"auth:{ip}", self.auth_limit):
                return JSONResponse({"detail": "rate_limited"}, status_code=429, headers={"Retry-After": "60"})
        elif path.startswith("/api/"):
            if not limiter.allow(f"gen:{ip}", self.general_limit):
                return JSONResponse({"detail": "rate_limited"}, status_code=429, headers={"Retry-After": "60"})
        return await call_next(request)
