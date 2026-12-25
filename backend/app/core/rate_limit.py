"""Lightweight sliding-window rate limiting middleware."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding window rate limiter with stricter auth limits."""

    def __init__(self, app):
        super().__init__(app)
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next) -> Response:
        settings = get_settings()
        path = request.url.path

        # Never rate-limit health checks or OpenAPI schema
        if path in {"/health", "/", "/openapi.json", "/docs", "/redoc"}:
            return await call_next(request)

        # Skip rate limiting during automated pytest runs when disabled
        if settings.app_env == "test":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_auth = path.startswith(f"{settings.api_prefix}/auth/login") or path.startswith(
            f"{settings.api_prefix}/auth/register"
        )
        limit = settings.auth_rate_limit_per_minute if is_auth else settings.rate_limit_requests_per_minute
        bucket_key = f"{client_ip}:{'auth' if is_auth else 'api'}"
        window = 60.0
        now = time.monotonic()

        with self._lock:
            q = self._buckets[bucket_key]
            while q and (now - q[0]) > window:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window - (now - q[0])))
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Rate limit exceeded. Please wait before retrying.",
                        "retry_after_seconds": retry_after,
                    },
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        return response
