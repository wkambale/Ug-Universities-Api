from __future__ import annotations

import math
import threading
import time
from collections import deque

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings
from app.core.responses import error_response

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_MAX_TRACKED_CLIENTS = 10_000


class RequestSizeLimitMiddleware:
    """Reject HTTP requests whose declared or streamed body exceeds MAX_REQUEST_BODY_BYTES."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        max_bytes = settings.MAX_REQUEST_BODY_BYTES
        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        raw_cl = headers.get(b"content-length")
        if raw_cl is not None:
            try:
                content_length = int(raw_cl.decode("ascii"))
            except (UnicodeDecodeError, ValueError):
                response = error_response(message="Invalid Content-Length header.", code=400)
                await response(scope, receive, send)
                return
            if content_length > max_bytes:
                response = error_response(
                    message=f"Request payload exceeds the {max_bytes} byte limit.",
                    code=413,
                )
                await response(scope, receive, send)
                return

        method = str(scope.get("method", "GET")).upper()
        if method not in _WRITE_METHODS and raw_cl is None and b"transfer-encoding" not in headers:
            await self.app(scope, receive, send)
            return

        chunks: list[bytes] = []
        total_bytes = 0
        while True:
            message = await receive()
            msg_type = message["type"]
            if msg_type == "http.disconnect":
                return
            if msg_type != "http.request":
                continue
            chunk = message.get("body", b"")
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                response = error_response(
                    message=f"Request payload exceeds the {max_bytes} byte limit.",
                    code=413,
                )
                await response(scope, receive, send)
                return
            if chunk:
                chunks.append(chunk)
            if not message.get("more_body", False):
                break

        full_body = b"".join(chunks)
        body_sent = False

        async def replay_receive() -> Message:
            nonlocal body_sent
            if not body_sent:
                body_sent = True
                return {"type": "http.request", "body": full_body, "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


class SlidingWindowRateLimiter:
    """Thread-safe bounded in-memory sliding-window rate limiter."""

    def __init__(self, *, window_seconds: float = 60.0) -> None:
        self._window_seconds = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(self, key: str, *, limit: int) -> tuple[bool, int]:
        """Record an attempt and return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window_seconds
        with self._lock:
            if key not in self._buckets and len(self._buckets) >= _MAX_TRACKED_CLIENTS:
                oldest_key = next(iter(self._buckets))
                del self._buckets[oldest_key]
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, math.ceil(self._window_seconds - (now - bucket[0])))
                return False, retry_after
            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter(window_seconds=60.0)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Apply sliding-window rate limits to write and bulk export endpoints."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        bucket_name: str | None = None
        limit = 0
        if request.method in _WRITE_METHODS:
            bucket_name = "write"
            limit = settings.WRITE_RATE_LIMIT_PER_MINUTE
        elif request.method == "GET" and (
            request.url.path.startswith("/api/v1/universities/export/")
            or request.url.path.startswith("/api/v1/export/")
        ):
            bucket_name = "export"
            limit = settings.EXPORT_RATE_LIMIT_PER_MINUTE

        if bucket_name is not None:
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = rate_limiter.check(f"{bucket_name}:{client_ip}", limit=limit)
            if not allowed:
                return error_response(
                    message="Rate limit exceeded. Try again later.",
                    code=429,
                    headers={"Retry-After": str(retry_after)},
                )

        return await call_next(request)
