from __future__ import annotations

import logging
import secrets

from fastapi import HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

bearer_scheme = HTTPBearer()
audit_logger = logging.getLogger("african_universities.audit")


def _audit_admin_access(request: Request, *, outcome: str, reason: str | None = None) -> None:
    """Emit a structured audit log entry for administrative routes without logging secrets."""
    request_id = getattr(request.state, "request_id", None)
    client_ip = request.client.host if request.client else "unknown"
    extra: dict[str, object] = {
        "event": outcome,
        "method": request.method,
        "path": request.url.path,
        "client_ip": client_ip,
        "request_id": request_id,
    }
    if reason:
        extra["reason"] = reason
    if outcome == "admin_auth_granted":
        audit_logger.info(
            "admin_auth_granted method=%s path=%s client_ip=%s request_id=%s",
            request.method,
            request.url.path,
            client_ip,
            request_id,
            extra=extra,
        )
    else:
        audit_logger.warning(
            "admin_auth_denied method=%s path=%s client_ip=%s request_id=%s reason=%s",
            request.method,
            request.url.path,
            client_ip,
            request_id,
            reason or "invalid_token",
            extra=extra,
        )


def require_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
) -> None:
    """Validate the bearer token against ADMIN_TOKEN using constant-time comparison."""
    expected = settings.ADMIN_TOKEN.strip()
    provided = credentials.credentials.strip()
    if not expected or not provided:
        _audit_admin_access(request, outcome="admin_auth_denied", reason="empty_token")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized.",
        )
    if not secrets.compare_digest(
        provided.encode("utf-8"),
        expected.encode("utf-8"),
    ):
        _audit_admin_access(request, outcome="admin_auth_denied", reason="token_mismatch")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized.",
        )
    _audit_admin_access(request, outcome="admin_auth_granted")
