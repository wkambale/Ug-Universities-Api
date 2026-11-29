from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import asc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.catalog.compat import seed_all_countries
from app.catalog.enums import (
    AccreditationStatus,
    CoverageStatus,
    DomainVerificationStatus,
    InstitutionType,
    OwnershipType,
    VerificationStatus,
)
from app.catalog.identifiers import normalize_domain, normalize_search_text
from app.catalog.institutions_router import _institution_load_options
from app.catalog.models import (
    AccreditationRecord,
    Country,
    Domain,
    Institution,
    RegulatoryAuthority,
)
from app.catalog.schemas import (
    ApiMeta,
    AuthoritySummary,
    CountrySummary,
    DomainOut,
    InstitutionListResponse,
    InstitutionOut,
    PaginationMeta,
    SourceOut,
)
from app.core.responses import ErrorResponse, error_response
from app.database import get_db
from app.universities.repository import _escape_like

countries_router = APIRouter()
domains_router = APIRouter()
accreditation_router = APIRouter()

_ACCREDITATION_DEFINITIONS: dict[AccreditationStatus, str] = {
    AccreditationStatus.accredited: "Formally accredited or chartered by the national higher-education authority.",
    AccreditationStatus.provisionally_accredited: "Operating under a temporary or provisional license pending full charter.",
    AccreditationStatus.registered: "Officially registered on a statutory government or regulatory list.",
    AccreditationStatus.recognised: "Recognised by a competent national education body.",
    AccreditationStatus.suspended: "Accreditation or operating authority is currently suspended.",
    AccreditationStatus.revoked: "Accreditation or operating license has been revoked.",
    AccreditationStatus.expired: "Recorded accreditation validity window has elapsed.",
    AccreditationStatus.not_verified: "Regulatory accreditation status has not yet been independently verified.",
    AccreditationStatus.unknown: "Accreditation status could not be determined from available sources.",
}

_DOMAIN_DISCLAIMER = (
    "Domain lookup reflects institutional domain records only and does not verify "
    "individual student or staff affiliation."
)


class InstitutionSummary(BaseModel):
    id: str
    slug: str
    name: str
    abbreviation: str | None = None
    institution_type: str
    ownership: str
    verification_status: str
    country: CountrySummary

    @classmethod
    def from_model(cls, institution: Institution) -> InstitutionSummary:
        return cls(
            id=institution.aua_id,
            slug=institution.slug,
            name=institution.name,
            abbreviation=institution.abbreviation,
            institution_type=institution.institution_type,
            ownership=institution.ownership,
            verification_status=institution.verification_status,
            country=CountrySummary.from_model(institution.country),
        )


class CountryOut(BaseModel):
    code: str
    alpha3: str
    numeric_code: str
    name: str
    official_name: str
    region: str
    subregion: str
    coverage_status: str
    institution_count: int
    verified_institution_count: int


class CountryDetailOut(CountryOut):
    authorities: list[AuthoritySummary] = Field(default_factory=list)


class CountryListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[CountryOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class CountryDetailResponse(BaseModel):
    status: Literal["success"] = "success"
    data: CountryDetailOut
    meta: ApiMeta = Field(default_factory=ApiMeta)


class CountryStatsOut(BaseModel):
    country: CountrySummary
    coverage_status: str
    total_institutions: int
    active_institutions: int
    by_institution_type: dict[str, int]
    by_ownership: dict[str, int]
    by_verification_status: dict[str, int]
    verified_domains: int
    authorities_count: int


class CountryStatsResponse(BaseModel):
    status: Literal["success"] = "success"
    data: CountryStatsOut
    meta: ApiMeta = Field(default_factory=ApiMeta)


class DomainDirectoryItem(BaseModel):
    id: str
    domain: str
    domain_type: str
    verification_status: str
    is_primary: bool
    last_verified_at: datetime | None = None
    source: SourceOut | None = None
    institution: InstitutionSummary


class DomainDirectoryResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[DomainDirectoryItem]
    meta: PaginationMeta


class DomainLookupOut(BaseModel):
    query: str
    normalized_domain: str
    matched: bool
    match_type: Literal["exact", "parent_domain", "unmatched"]
    institution: InstitutionSummary | None = None
    domain_record: DomainOut | None = None
    disclaimer: str = _DOMAIN_DISCLAIMER


class DomainLookupResponse(BaseModel):
    status: Literal["success"] = "success"
    data: DomainLookupOut
    meta: ApiMeta = Field(default_factory=ApiMeta)


class AuthorityDetailOut(AuthoritySummary):
    country: CountrySummary


class AuthorityListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[AuthorityDetailOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class AccreditationStatusInfo(BaseModel):
    status: str
    description: str


class AccreditationStatusListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[AccreditationStatusInfo]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class AccreditationSearchItem(BaseModel):
    id: str
    status: str
    accreditation_type: str | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    validity_disclosed: bool
    last_verified_at: datetime | None = None
    notes: str | None = None
    institution: InstitutionSummary
    authority: AuthoritySummary | None = None
    source: SourceOut | None = None


class AccreditationSearchResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[AccreditationSearchItem]
    meta: PaginationMeta


async def _get_country_by_code(db: AsyncSession, code: str) -> Country | None:
    cleaned = code.strip().upper()
    existing_count = int((await db.execute(select(func.count(Country.id)))).scalar() or 0)
    if existing_count == 0:
        await seed_all_countries(db)
        await db.commit()
    return (
        await db.execute(
            select(Country)
            .options(selectinload(Country.authorities))
            .where(or_(Country.alpha2 == cleaned, Country.alpha3 == cleaned))
        )
    ).scalar_one_or_none()


@countries_router.get(
    "",
    response_model=CountryListResponse,
    summary="List African countries",
    tags=["Countries"],
)
async def list_countries(
    subregion: str | None = Query(default=None, max_length=60),
    coverage_status: CoverageStatus | None = Query(default=None),
    has_institutions: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> CountryListResponse:
    """List African countries in scope with live institution counts and coverage states."""
    existing_count = int((await db.execute(select(func.count(Country.id)))).scalar() or 0)
    if existing_count < 54:
        await seed_all_countries(db)
        await db.commit()

    query = select(Country).order_by(asc(Country.name))
    if subregion:
        query = query.where(
            Country.subregion.ilike(f"%{_escape_like(subregion.strip())}%", escape="\\")
        )
    if coverage_status:
        query = query.where(Country.coverage_status == coverage_status.value)

    countries = (await db.execute(query)).scalars().all()

    total_rows = (
        await db.execute(
            select(Institution.country_id, func.count(Institution.id))
            .where(Institution.is_active.is_(True))
            .group_by(Institution.country_id)
        )
    ).all()
    counts_by_country = {int(row[0]): int(row[1]) for row in total_rows}

    verified_rows = (
        await db.execute(
            select(Institution.country_id, func.count(Institution.id))
            .where(
                Institution.is_active.is_(True),
                Institution.verification_status == VerificationStatus.verified.value,
            )
            .group_by(Institution.country_id)
        )
    ).all()
    verified_by_country = {int(row[0]): int(row[1]) for row in verified_rows}

    items: list[CountryOut] = []
    for c in countries:
        inst_count = counts_by_country.get(c.id, 0)
        if has_institutions is True and inst_count == 0:
            continue
        if has_institutions is False and inst_count > 0:
            continue
        items.append(
            CountryOut(
                code=c.alpha2,
                alpha3=c.alpha3,
                numeric_code=c.numeric_code,
                name=c.name,
                official_name=c.official_name,
                region=c.region,
                subregion=c.subregion,
                coverage_status=c.coverage_status,
                institution_count=inst_count,
                verified_institution_count=verified_by_country.get(c.id, 0),
            )
        )

    return CountryListResponse(data=items)


@countries_router.get(
    "/{code}",
    response_model=CountryDetailResponse,
    responses={404: {"model": ErrorResponse, "description": "Country not found"}},
    summary="Retrieve country details",
    tags=["Countries"],
)
async def get_country(
    code: str, db: AsyncSession = Depends(get_db)
) -> CountryDetailResponse | JSONResponse:
    """Return country metadata, institution counts, and registered regulatory authorities."""
    country = await _get_country_by_code(db, code)
    if country is None:
        return error_response(message="Country not found.", code=status.HTTP_404_NOT_FOUND)

    inst_count = int(
        (
            await db.execute(
                select(func.count(Institution.id)).where(
                    Institution.country_id == country.id,
                    Institution.is_active.is_(True),
                )
            )
        ).scalar()
        or 0
    )
    verified_count = int(
        (
            await db.execute(
                select(func.count(Institution.id)).where(
                    Institution.country_id == country.id,
                    Institution.is_active.is_(True),
                    Institution.verification_status == VerificationStatus.verified.value,
                )
            )
        ).scalar()
        or 0
    )

    return CountryDetailResponse(
        data=CountryDetailOut(
            code=country.alpha2,
            alpha3=country.alpha3,
            numeric_code=country.numeric_code,
            name=country.name,
            official_name=country.official_name,
            region=country.region,
            subregion=country.subregion,
            coverage_status=country.coverage_status,
            institution_count=inst_count,
            verified_institution_count=verified_count,
            authorities=[AuthoritySummary.model_validate(a) for a in country.authorities],
        )
    )


@countries_router.get(
    "/{code}/institutions",
    response_model=InstitutionListResponse,
    responses={404: {"model": ErrorResponse, "description": "Country not found"}},
    summary="List institutions in a country",
    tags=["Countries"],
)
async def list_country_institutions(
    code: str,
    institution_type: InstitutionType | None = Query(default=None),
    ownership: OwnershipType | None = Query(default=None),
    verification_status: VerificationStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> InstitutionListResponse | JSONResponse:
    """List active canonical institutions within the requested African country."""
    country = await _get_country_by_code(db, code)
    if country is None:
        return error_response(message="Country not found.", code=status.HTTP_404_NOT_FOUND)

    query = (
        select(Institution)
        .options(*_institution_load_options())
        .where(Institution.country_id == country.id, Institution.is_active.is_(True))
    )
    if institution_type:
        query = query.where(Institution.institution_type == institution_type.value)
    if ownership:
        query = query.where(Institution.ownership == ownership.value)
    if verification_status:
        query = query.where(Institution.verification_status == verification_status.value)

    total_count = int(
        (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    )
    rows = (
        (
            await db.execute(
                query.order_by(asc(Institution.name))
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    total_pages = (total_count + page_size - 1) // page_size
    next_page = page + 1 if page < total_pages else None
    prev_page = None if total_pages == 0 or page <= 1 else min(page - 1, total_pages)

    def make_url(p: int | None) -> str | None:
        if p is None:
            return None
        params: dict[str, str | int] = {"page": p, "page_size": page_size}
        if institution_type:
            params["institution_type"] = institution_type.value
        if ownership:
            params["ownership"] = ownership.value
        if verification_status:
            params["verification_status"] = verification_status.value
        return f"/api/v1/countries/{country.alpha2}/institutions?{urlencode(params)}"

    return InstitutionListResponse(
        data=[InstitutionOut.from_model(row) for row in rows],
        meta=PaginationMeta(
            count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            next=make_url(next_page),
            previous=make_url(prev_page),
        ),
    )


@countries_router.get(
    "/{code}/stats",
    response_model=CountryStatsResponse,
    responses={404: {"model": ErrorResponse, "description": "Country not found"}},
    summary="Country statistics",
    tags=["Countries"],
)
async def get_country_stats(
    code: str, db: AsyncSession = Depends(get_db)
) -> CountryStatsResponse | JSONResponse:
    """Return real database-computed institution and verification statistics for a country."""
    country = await _get_country_by_code(db, code)
    if country is None:
        return error_response(message="Country not found.", code=status.HTTP_404_NOT_FOUND)

    total = int(
        (
            await db.execute(
                select(func.count(Institution.id)).where(Institution.country_id == country.id)
            )
        ).scalar()
        or 0
    )
    active = int(
        (
            await db.execute(
                select(func.count(Institution.id)).where(
                    Institution.country_id == country.id, Institution.is_active.is_(True)
                )
            )
        ).scalar()
        or 0
    )
    by_type = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(Institution.institution_type, func.count(Institution.id))
                .where(Institution.country_id == country.id, Institution.is_active.is_(True))
                .group_by(Institution.institution_type)
            )
        ).all()
    }
    by_ownership = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(Institution.ownership, func.count(Institution.id))
                .where(Institution.country_id == country.id, Institution.is_active.is_(True))
                .group_by(Institution.ownership)
            )
        ).all()
    }
    by_verification = {
        str(r[0]): int(r[1])
        for r in (
            await db.execute(
                select(Institution.verification_status, func.count(Institution.id))
                .where(Institution.country_id == country.id, Institution.is_active.is_(True))
                .group_by(Institution.verification_status)
            )
        ).all()
    }
    verified_domains = int(
        (
            await db.execute(
                select(func.count(Domain.id))
                .join(Institution, Domain.institution_id == Institution.id)
                .where(
                    Institution.country_id == country.id,
                    Domain.verification_status == DomainVerificationStatus.verified.value,
                )
            )
        ).scalar()
        or 0
    )

    return CountryStatsResponse(
        data=CountryStatsOut(
            country=CountrySummary.from_model(country),
            coverage_status=country.coverage_status,
            total_institutions=total,
            active_institutions=active,
            by_institution_type=by_type,
            by_ownership=by_ownership,
            by_verification_status=by_verification,
            verified_domains=verified_domains,
            authorities_count=len(country.authorities),
        )
    )


@domains_router.get(
    "",
    response_model=DomainDirectoryResponse,
    summary="List institutional domains",
    tags=["Domains"],
)
async def list_domains_directory(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    verification_status: DomainVerificationStatus | None = Query(default=None),
    is_primary: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> DomainDirectoryResponse:
    """List institutional domains with institution context and verification states."""
    query = (
        select(Domain)
        .join(Institution, Domain.institution_id == Institution.id)
        .join(Country, Institution.country_id == Country.id)
        .options(
            selectinload(Domain.source),
            selectinload(Domain.institution).selectinload(Institution.country),
        )
        .where(Institution.is_active.is_(True))
    )
    if country:
        query = query.where(Country.alpha2 == country.strip().upper())
    if verification_status:
        query = query.where(Domain.verification_status == verification_status.value)
    if is_primary is not None:
        query = query.where(Domain.is_primary == is_primary)

    total_count = int(
        (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    )
    rows = (
        (
            await db.execute(
                query.order_by(asc(Domain.domain)).offset((page - 1) * page_size).limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    total_pages = (total_count + page_size - 1) // page_size
    next_page = page + 1 if page < total_pages else None
    prev_page = None if total_pages == 0 or page <= 1 else min(page - 1, total_pages)

    def make_url(p: int | None) -> str | None:
        if p is None:
            return None
        params: dict[str, str | int] = {"page": p, "page_size": page_size}
        if country:
            params["country"] = country.strip().upper()
        if verification_status:
            params["verification_status"] = verification_status.value
        if is_primary is not None:
            params["is_primary"] = str(is_primary).lower()
        return f"/api/v1/domains?{urlencode(params)}"

    items = [
        DomainDirectoryItem(
            id=row.id,
            domain=row.domain,
            domain_type=row.domain_type,
            verification_status=row.verification_status,
            is_primary=row.is_primary,
            last_verified_at=row.last_verified_at,
            source=SourceOut.model_validate(row.source) if row.source else None,
            institution=InstitutionSummary.from_model(row.institution),
        )
        for row in rows
    ]

    return DomainDirectoryResponse(
        data=items,
        meta=PaginationMeta(
            count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            next=make_url(next_page),
            previous=make_url(prev_page),
        ),
    )


@domains_router.get(
    "/lookup",
    response_model=DomainLookupResponse,
    responses={422: {"model": ErrorResponse, "description": "Invalid domain syntax"}},
    summary="Lookup institutional domain",
    tags=["Domains"],
)
async def lookup_domain(
    domain: str = Query(..., min_length=3, max_length=255),
    db: AsyncSession = Depends(get_db),
) -> DomainLookupResponse | JSONResponse:
    """Resolve a hostname, URL, or email domain to its associated institution and evidence."""
    try:
        normalized = normalize_domain(domain)
    except ValueError as exc:
        return error_response(message=str(exc), code=status.HTTP_422_UNPROCESSABLE_CONTENT)

    base_stmt = (
        select(Domain)
        .options(
            selectinload(Domain.source),
            selectinload(Domain.institution).selectinload(Institution.country),
        )
        .join(Institution, Domain.institution_id == Institution.id)
        .where(Institution.is_active.is_(True))
    )

    # 1. Exact match
    exact = (await db.execute(base_stmt.where(Domain.domain == normalized))).scalars().first()
    if exact is not None:
        return DomainLookupResponse(
            data=DomainLookupOut(
                query=domain,
                normalized_domain=normalized,
                matched=True,
                match_type="exact",
                institution=InstitutionSummary.from_model(exact.institution),
                domain_record=DomainOut.from_model(exact),
            )
        )

    # 2. Parent-domain match for institutional subdomains (e.g. students.mak.ac.ug -> mak.ac.ug)
    labels = normalized.split(".")
    candidates = [".".join(labels[i:]) for i in range(1, len(labels) - 1)]
    if candidates:
        parent_matches = (
            (await db.execute(base_stmt.where(Domain.domain.in_(candidates)))).scalars().all()
        )
        if parent_matches:
            # Prefer longest matching parent domain
            best = max(parent_matches, key=lambda row: len(row.domain))
            return DomainLookupResponse(
                data=DomainLookupOut(
                    query=domain,
                    normalized_domain=normalized,
                    matched=True,
                    match_type="parent_domain",
                    institution=InstitutionSummary.from_model(best.institution),
                    domain_record=DomainOut.from_model(best),
                )
            )

    return DomainLookupResponse(
        data=DomainLookupOut(
            query=domain,
            normalized_domain=normalized,
            matched=False,
            match_type="unmatched",
            institution=None,
            domain_record=None,
        )
    )


@accreditation_router.get(
    "/authorities",
    response_model=AuthorityListResponse,
    summary="List regulatory authorities",
    tags=["Accreditation"],
)
async def list_authorities(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    db: AsyncSession = Depends(get_db),
) -> AuthorityListResponse:
    """List higher-education regulatory authorities registered across African countries."""
    query = (
        select(RegulatoryAuthority)
        .join(Country, RegulatoryAuthority.country_id == Country.id)
        .options(selectinload(RegulatoryAuthority.country))
        .order_by(asc(Country.name), asc(RegulatoryAuthority.name))
    )
    if country:
        query = query.where(Country.alpha2 == country.strip().upper())
    rows = (await db.execute(query)).scalars().all()
    items = [
        AuthorityDetailOut(
            id=row.id,
            name=row.name,
            abbreviation=row.abbreviation,
            website=row.website,
            authority_type=row.authority_type,
            country=CountrySummary.from_model(row.country),
        )
        for row in rows
    ]
    return AuthorityListResponse(data=items)


@accreditation_router.get(
    "/statuses",
    response_model=AccreditationStatusListResponse,
    summary="List accreditation status values",
    tags=["Accreditation"],
)
async def list_accreditation_statuses() -> AccreditationStatusListResponse:
    """Return canonical accreditation status classifications and their meanings."""
    return AccreditationStatusListResponse(
        data=[
            AccreditationStatusInfo(status=st.value, description=desc_text)
            for st, desc_text in _ACCREDITATION_DEFINITIONS.items()
        ]
    )


@accreditation_router.get(
    "/search",
    response_model=AccreditationSearchResponse,
    summary="Search accreditation records",
    tags=["Accreditation"],
)
async def search_accreditation_records(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    accreditation_status: AccreditationStatus | None = Query(default=None, alias="status"),
    authority: str | None = Query(default=None, max_length=100),
    q: str | None = Query(default=None, max_length=100),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> AccreditationSearchResponse:
    """Search regulatory accreditation records preserving national terminology and validity metadata."""
    query = (
        select(AccreditationRecord)
        .join(Institution, AccreditationRecord.institution_id == Institution.id)
        .join(Country, Institution.country_id == Country.id)
        .outerjoin(RegulatoryAuthority, AccreditationRecord.authority_id == RegulatoryAuthority.id)
        .options(
            selectinload(AccreditationRecord.authority),
            selectinload(AccreditationRecord.source),
            selectinload(AccreditationRecord.institution).selectinload(Institution.country),
        )
        .where(Institution.is_active.is_(True))
    )
    if country:
        query = query.where(Country.alpha2 == country.strip().upper())
    if accreditation_status:
        query = query.where(AccreditationRecord.status == accreditation_status.value)
    if authority:
        esc_auth = _escape_like(authority.strip())
        query = query.where(
            or_(
                RegulatoryAuthority.name.ilike(f"%{esc_auth}%", escape="\\"),
                RegulatoryAuthority.abbreviation.ilike(f"%{esc_auth}%", escape="\\"),
            )
        )
    if q:
        norm_q = _escape_like(normalize_search_text(q))
        esc_raw = _escape_like(q.strip())
        query = query.where(
            or_(
                Institution.name_normalized.ilike(f"%{norm_q}%", escape="\\"),
                AccreditationRecord.accreditation_type.ilike(f"%{esc_raw}%", escape="\\"),
            )
        )

    total_count = int(
        (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    )
    rows = (
        (
            await db.execute(
                query.order_by(asc(Institution.name))
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    total_pages = (total_count + page_size - 1) // page_size
    next_page = page + 1 if page < total_pages else None
    prev_page = None if total_pages == 0 or page <= 1 else min(page - 1, total_pages)

    def make_url(p: int | None) -> str | None:
        if p is None:
            return None
        params: dict[str, str | int] = {"page": p, "page_size": page_size}
        if country:
            params["country"] = country.strip().upper()
        if accreditation_status:
            params["status"] = accreditation_status.value
        if authority:
            params["authority"] = authority.strip()
        if q:
            params["q"] = q.strip()
        return f"/api/v1/accreditation/search?{urlencode(params)}"

    items = [
        AccreditationSearchItem(
            id=row.id,
            status=row.status,
            accreditation_type=row.accreditation_type,
            valid_from=row.valid_from,
            valid_until=row.valid_until,
            validity_disclosed=(row.valid_from is not None or row.valid_until is not None),
            last_verified_at=row.last_verified_at,
            notes=row.notes,
            institution=InstitutionSummary.from_model(row.institution),
            authority=AuthoritySummary.model_validate(row.authority) if row.authority else None,
            source=SourceOut.model_validate(row.source) if row.source else None,
        )
        for row in rows
    ]

    return AccreditationSearchResponse(
        data=items,
        meta=PaginationMeta(
            count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            next=make_url(next_page),
            previous=make_url(prev_page),
        ),
    )
