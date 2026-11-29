from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.universities.models import University

router = APIRouter()


class StatsData(BaseModel):
    total: int
    active: int
    by_type: dict[str, int]
    by_location: dict[str, int]


class StatsResponse(BaseModel):
    status: Literal["success"] = "success"
    data: StatsData


@router.get(
    "/",
    response_model=StatsResponse,
    summary="Overall statistics",
    tags=["Stats"],
)
async def get_stats(db: AsyncSession = Depends(get_db)) -> StatsResponse:
    """Returns overall statistics including totals and breakdowns by location and type."""
    total_q = select(func.count(University.id))
    active_q = select(func.count(University.id)).filter(University.is_active.is_(True))

    total_res = await db.execute(total_q)
    active_res = await db.execute(active_q)

    total = total_res.scalar() or 0
    active = active_res.scalar() or 0

    type_q = (
        select(University.type, func.count())
        .filter(University.is_active.is_(True))
        .group_by(University.type)
    )
    type_res = await db.execute(type_q)
    by_type = {row[0]: row[1] for row in type_res.all()}

    loc_q = (
        select(University.location, func.count())
        .filter(University.is_active.is_(True))
        .group_by(University.location)
        .order_by(func.count().desc())
        .limit(10)
    )
    loc_res = await db.execute(loc_q)
    by_location = {row[0]: row[1] for row in loc_res.all()}

    return StatsResponse(
        data=StatsData(
            total=total,
            active=active,
            by_type=by_type,
            by_location=by_location,
        )
    )
