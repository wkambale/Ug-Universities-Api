import logging

from fastapi import Request

from app.core.responses import error_response

logger = logging.getLogger("uvicorn.error")


async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all for unhandled exceptions without exposing internal details."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return error_response(
        message="An internal server error occurred.",
        code=500,
    )


async def http_exception_handler(request: Request, exc: Exception):
    """Return HTTPException responses in the standard JSON error envelope."""
    status_code = getattr(exc, "status_code", 400)
    detail = getattr(exc, "detail", "Unknown error")
    return error_response(
        message=str(detail),
        code=int(status_code),
    )
