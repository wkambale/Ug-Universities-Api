from __future__ import annotations

import logging
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError

from app.core.responses import error_response

logger = logging.getLogger("africa_universities_api.errors")


async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all for unhandled exceptions without exposing internal details."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return error_response(
        message="An internal server error occurred.",
        code=500,
    )


async def http_exception_handler(request: Request, exc: Exception):
    """Return HTTPException responses in the standard JSON error envelope."""
    status_code = int(getattr(exc, "status_code", 400))
    detail = getattr(exc, "detail", "Unknown error")
    raw_headers = getattr(exc, "headers", None)
    headers = dict(raw_headers) if isinstance(raw_headers, dict) else None
    return error_response(
        message=str(detail),
        code=status_code,
        headers=headers,
    )


async def validation_exception_handler(request: Request, exc: Exception):
    """Return Pydantic and FastAPI RequestValidationError responses in the error envelope."""
    details: list[dict[str, Any]] = []
    if isinstance(exc, RequestValidationError):
        for err in exc.errors():
            details.append(
                {
                    "loc": [str(part) for part in err.get("loc", ())],
                    "msg": str(err.get("msg", "Invalid value")),
                    "type": str(err.get("type", "value_error")),
                }
            )
    return error_response(
        message="Request validation failed.",
        code=422,
        details=details or None,
    )
