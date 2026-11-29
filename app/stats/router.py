from __future__ import annotations

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import asc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.compat import seed_all_countries
from app.catalog.enums import DomainVerificationStatus, ReviewStatus, VerificationStatus
from app.catalog.models import (
    AccreditationRecord,
    Campus,
    ChangeLog,
    Country,
    Domain,
    Institution,
    RegulatoryAuthority,
)
from app.catalog.schemas import ApiMeta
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


class CountryCoverageItem(BaseModel):
    code: str
    name: str
    subregion: str
    coverage_status: str
    institution_count: int
    verified_count: int


class CountryCoverageStatsData(BaseModel):
    countries_in_scope: int
    countries_with_published_data: int
    by_coverage_status: dict[str, int]
    by_subregion: dict[str, int]
    countries: list[CountryCoverageItem]


class CountryCoverageStatsResponse(BaseModel):
    status: Literal["success"] = "success"
    data: CountryCoverageStatsData
    meta: ApiMeta = Field(default_factory=ApiMeta)


class InstitutionStatsData(BaseModel):
    total_institutions: int
    active_institutions: int
    by_institution_type: dict[str, int]
    by_ownership: dict[str, int]
    by_verification_status: dict[str, int]
    verified_domains: int
    total_campuses: int
    records_awaiting_review: int
    last_updated: datetime | None = None


class InstitutionStatsResponse(BaseModel):
    status: Literal["success"] = "success"
    data: InstitutionStatsData
    meta: ApiMeta = Field(default_factory=ApiMeta)


class AccreditationStatsData(BaseModel):
    total_records: int
    authorities_count: int
    by_status: dict[str, int]
    records_with_validity_dates: int
    records_without_validity_dates: int


class AccreditationStatsResponse(BaseModel):
    status: Literal["success"] = "success"
    data: AccreditationStatsData
    meta: ApiMeta = Field(default_factory=ApiMeta)


@router.get(
    "/",
    response_model=StatsResponse,
    summary="Overall statistics",
    tags=["Stats"],
)
async def get_stats(db: AsyncSession = Depends(get_db)) -> StatsResponse:
    """Returns overall legacy statistics including totals and breakdowns by location and type."""
    total_q = select(func.count(University.id))
    active_q = select(func.count(University.id)).filter(University.is_active.is_(True))

    total = int((await db.execute(total_q)).scalar() or 0)
    active = int((await db.execute(active_q)).scalar() or 0)

    type_q = (
        select(University.type, func.count())
        .filter(University.is_active.is_(True))
        .group_by(University.type)
    )
    by_type = {str(row[0]): int(row[1]) for row in (await db.execute(type_q)).all()}

    loc_q = (
        select(University.location, func.count())
        .filter(University.is_active.is_(True))
        .group_by(University.location)
        .order_by(func.count().desc())
        .limit(10)
    )
    by_location = {str(row[0]): int(row[1]) for row in (await db.execute(loc_q)).all()}

    return StatsResponse(
        data=StatsData(
            total=total,
            active=active,
            by_type=by_type,
            by_location=by_location,
        )
    )


@router.get(
    "/countries",
    response_model=CountryCoverageStatsResponse,
    summary="Continental country coverage statistics",
    tags=["Stats"],
)
async def get_country_coverage_stats(
    db: AsyncSession = Depends(get_db),
) -> CountryCoverageStatsResponse:
    """Return real database-computed coverage metrics across all 54 African countries."""
    existing_count = int((await db.execute(select(func.count(Country.id)))).scalar() or 0)
    if existing_count < 54:
        await seed_all_countries(db)
        await db.commit()

    countries = (await db.execute(select(Country).order_by(asc(Country.name)))).scalars().all()
    active_by_country = {
        int(row[0]): int(row[1])
        for row in (
            await db.execute(
                select(Institution.country_id, func.count(Institution.id))
                .where(Institution.is_active.is_(True))
                .group_by(Institution.country_id)
            )
        ).all()
    }
    verified_by_country = {
        int(row[0]): int(row[1])
        for row in (
            await db.execute(
                select(Institution.country_id, func.count(Institution.id))
                .where(
                    Institution.is_active.is_(True),
                    Institution.verification_status == VerificationStatus.verified.value,
                )
                .group_by(Institution.country_id)
            )
        ).all()
    }

    by_coverage: dict[str, int] = {}
    by_subregion: dict[str, int] = {}
    items: list[CountryCoverageItem] = []
    published_countries = 0

    for c in countries:
        inst_count = active_by_country.get(c.id, 0)
        if inst_count > 0:
            published_countries += 1
        by_coverage[c.coverage_status] = by_coverage.get(c.coverage_status, 0) + 1
        by_subregion[c.subregion] = by_subregion.get(c.subregion, 0) + inst_count
        items.append(
            CountryCoverageItem(
                code=c.alpha2,
                name=c.name,
                subregion=c.subregion,
                coverage_status=c.coverage_status,
                institution_count=inst_count,
                verified_count=verified_by_country.get(c.id, 0),
            )
        )

    return CountryCoverageStatsResponse(
        data=CountryCoverageStatsData(
            countries_in_scope=len(countries),
            countries_with_published_data=published_countries,
            by_coverage_status=by_coverage,
            by_subregion=by_subregion,
            countries=items,
        )
    )


@router.get(
    "/institutions",
    response_model=InstitutionStatsResponse,
    summary="Continental institution statistics",
    tags=["Stats"],
)
async def get_institution_stats(db: AsyncSession = Depends(get_db)) -> InstitutionStatsResponse:
    """Return continental institution, campus, domain verification, and review queue totals."""
    total = int((await db.execute(select(func.count(Institution.id)))).scalar() or 0)
    active = int(
        (
            await db.execute(
                select(func.count(Institution.id)).where(Institution.is_active.is_(True))
            )
        ).scalar()
        or 0
    )
    by_type = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(Institution.institution_type, func.count(Institution.id))
                .where(Institution.is_active.is_(True))
                .group_by(Institution.institution_type)
            )
        ).all()
    }
    by_ownership = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(Institution.ownership, func.count(Institution.id))
                .where(Institution.is_active.is_(True))
                .group_by(Institution.ownership)
            )
        ).all()
    }
    by_verification = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(Institution.verification_status, func.count(Institution.id))
                .where(Institution.is_active.is_(True))
                .group_by(Institution.verification_status)
            )
        ).all()
    }
    verified_domains = int(
        (
            await db.execute(
                select(func.count(Domain.id)).where(
                    Domain.verification_status == DomainVerificationStatus.verified.value
                )
            )
        ).scalar()
        or 0
    )
    total_campuses = int((await db.execute(select(func.count(Campus.id)))).scalar() or 0)
    pending_review = int(
        (
            await db.execute(
                select(func.count(ChangeLog.id)).where(
                    ChangeLog.review_status == ReviewStatus.pending.value
                )
            )
        ).scalar()
        or 0
    )
    last_updated = (
        await db.execute(
            select(func.max(func.coalesce(Institution.updated_at, Institution.created_at)))
        )
    ).scalar()

    return InstitutionStatsResponse(
        data=InstitutionStatsData(
            total_institutions=total,
            active_institutions=active,
            by_institution_type=by_type,
            by_ownership=by_ownership,
            by_verification_status=by_verification,
            verified_domains=verified_domains,
            total_campuses=total_campuses,
            records_awaiting_review=pending_review,
            last_updated=last_updated,
        )
    )


@router.get(
    "/accreditation",
    response_model=AccreditationStatsResponse,
    summary="Continental accreditation statistics",
    tags=["Stats"],
)
async def get_accreditation_stats(
    db: AsyncSession = Depends(get_db),
) -> AccreditationStatsResponse:
    """Return breakdown of accreditation records and regulatory authorities."""
    total_records = int(
        (await db.execute(select(func.count(AccreditationRecord.id)))).scalar() or 0
    )
    authorities_count = int(
        (await db.execute(select(func.count(RegulatoryAuthority.id)))).scalar() or 0
    )
    by_status = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(AccreditationRecord.status, func.count(AccreditationRecord.id)).group_by(
                    AccreditationRecord.status
                )
            )
        ).all()
    }
    with_validity = int(
        (
            await db.execute(
                select(func.count(AccreditationRecord.id)).where(
                    (AccreditationRecord.valid_from.isnot(None))
                    | (AccreditationRecord.valid_until.isnot(None))
                )
            )
        ).scalar()
        or 0
    )
    return AccreditationStatsResponse(
        data=AccreditationStatsData(
            total_records=total_records,
            authorities_count=authorities_count,
            by_status=by_status,
            records_with_validity_dates=with_validity,
            records_without_validity_dates=total_records - with_validity,
        )
    )
