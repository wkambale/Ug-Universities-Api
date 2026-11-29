import logging
from typing import Literal

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.responses import ErrorResponse, error_response
from app.database import get_db

logger = logging.getLogger("africa_universities_api.health")

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadinessResponse(BaseModel):
    status: Literal["ready"] = "ready"


@router.get("/health", response_model=HealthResponse, summary="Liveness check", tags=["Health"])
async def health() -> HealthResponse:
    """Liveness check returning 200 while the process is running."""
    return HealthResponse()


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ErrorResponse, "description": "Database unavailable"}},
    summary="Readiness check",
    tags=["Health"],
)
async def readiness(db: AsyncSession = Depends(get_db)) -> ReadinessResponse | JSONResponse:
    """Readiness check verifying database connectivity without leaking internals."""
    try:
        await db.execute(text("SELECT 1"))
        return ReadinessResponse()
    except Exception:
        logger.exception("Readiness database connectivity check failed")
        return error_response(
            message="Database unavailable.",
            code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
