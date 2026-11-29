from __future__ import annotations

import hashlib
from typing import Any

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_CACHEABLE_METHODS = frozenset({"GET", "HEAD"})
_DEFAULT_CACHE_CONTROL = "public, max-age=60, stale-while-revalidate=300"


def compute_weak_etag(body: bytes) -> str:
    """Return a deterministic RFC 9110 weak ETag from response payload bytes."""
    digest = hashlib.sha256(body).hexdigest()[:24]
    return f'W/"{digest}"'


def _strip_weak_prefix(tag: str) -> str:
    cleaned = tag.strip()
    if cleaned.startswith("W/"):
        return cleaned[2:].strip()
    return cleaned


def if_none_match_matches(header_value: str | None, etag: str) -> bool:
    """Evaluate RFC 9110 Section 13.1.2 weak ETag comparison against If-None-Match."""
    if not header_value:
        return False
    target = _strip_weak_prefix(etag)
    for raw_candidate in header_value.split(","):
        candidate = raw_candidate.strip()
        if candidate == "*":
            return True
        if _strip_weak_prefix(candidate) == target:
            return True
    return False


class ConditionalCacheMiddleware:
    """Add ETag, Cache-Control, Vary, and 304 Not Modified handling to public /api/v1/ GET routes."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        cache_control: str = _DEFAULT_CACHE_CONTROL,
    ) -> None:
        self.app = app
        self.cache_control = cache_control

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method", "GET")).upper()
        path = str(scope.get("path", ""))
        if method not in _CACHEABLE_METHODS or not path.startswith("/api/v1/"):
            await self.app(scope, receive, send)
            return

        request_headers = Headers(scope=scope)
        if_none_match = request_headers.get("if-none-match")

        status_code: int | None = None
        response_headers: list[tuple[bytes, bytes]] = []
        body_chunks: list[bytes] = []
        passthrough = False

        async def capture_send(message: Message) -> None:
            nonlocal status_code, response_headers, passthrough
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                response_headers = list(message.get("headers", []))
                if status_code != 200:
                    passthrough = True
                    await send(message)
                return

            if message["type"] == "http.response.body":
                if passthrough:
                    await send(message)
                    return
                chunk = bytes(message.get("body", b""))
                if chunk:
                    body_chunks.append(chunk)
                if not message.get("more_body", False):
                    await self._finalize(
                        send=send,
                        status_code=status_code or 200,
                        raw_headers=response_headers,
                        body=b"".join(body_chunks),
                        if_none_match=if_none_match,
                        is_head=(method == "HEAD"),
                    )
                return

            await send(message)

        await self.app(scope, receive, capture_send)

    async def _finalize(
        self,
        *,
        send: Send,
        status_code: int,
        raw_headers: list[tuple[bytes, bytes]],
        body: bytes,
        if_none_match: str | None,
        is_head: bool,
    ) -> None:
        headers = MutableHeaders(raw=raw_headers)
        etag = headers.get("etag") or compute_weak_etag(body)
        headers["ETag"] = etag
        if "cache-control" not in headers:
            headers["Cache-Control"] = self.cache_control
        existing_vary = [
            part.strip() for part in headers.get("vary", "").split(",") if part.strip()
        ]
        for token in ("Accept", "Origin"):
            if not any(part.lower() == token.lower() for part in existing_vary):
                existing_vary.append(token)
        headers["Vary"] = ", ".join(existing_vary)

        if if_none_match_matches(if_none_match, etag):
            for header_to_drop in ("content-length", "content-type"):
                if header_to_drop in headers:
                    del headers[header_to_drop]
            start_msg: dict[str, Any] = {
                "type": "http.response.start",
                "status": 304,
                "headers": headers.raw,
            }
            await send(start_msg)
            await send({"type": "http.response.body", "body": b"", "more_body": False})
            return

        headers["Content-Length"] = str(len(body))
        await send({"type": "http.response.start", "status": status_code, "headers": headers.raw})
        await send(
            {
                "type": "http.response.body",
                "body": b"" if is_head else body,
                "more_body": False,
            }
        )
