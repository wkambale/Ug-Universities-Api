import logging

from fastapi import APIRouter, Depends, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.responses import error_response
from app.database import get_db

logger = logging.getLogger("ug_universities_api.health")

router = APIRouter()


@router.get("/health", tags=["Health"])
async def health():
    """Liveness check returning 200 while the process is running."""
    return {"status": "ok"}


@router.get("/ready", tags=["Health"])
async def readiness(db: AsyncSession = Depends(get_db)):
    """Readiness check verifying database connectivity without leaking internals."""
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        logger.exception("Readiness database connectivity check failed")
        return error_response(
            message="Database unavailable.",
            code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
