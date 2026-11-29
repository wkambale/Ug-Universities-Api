from __future__ import annotations

from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import asc, desc, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.catalog.compat import ensure_country, load_country_reference_map
from app.catalog.enums import (
    CoverageStatus,
    DomainVerificationStatus,
    InstitutionStatus,
    ReviewStatus,
)
from app.catalog.identifiers import (
    AUA_ID_PATTERN,
    next_aua_id,
    normalize_search_text,
    slugify_institution,
)
from app.catalog.models import (
    AccreditationRecord,
    Campus,
    ChangeLog,
    Country,
    Domain,
    Institution,
    InstitutionIdentifier,
    InstitutionMerger,
    InstitutionSource,
)
from app.catalog.schemas import (
    AccreditationListResponse,
    AccreditationOut,
    CampusCreateRequest,
    CampusDetailResponse,
    CampusListResponse,
    CampusOut,
    DomainListResponse,
    DomainOut,
    InstitutionCreateRequest,
    InstitutionDetailResponse,
    InstitutionFilters,
    InstitutionListResponse,
    InstitutionOut,
    InstitutionUpdateRequest,
    PaginationMeta,
    ResolutionOut,
    ResolutionResponse,
    SourceListResponse,
    SourceOut,
)
from app.core.responses import ErrorResponse, error_response
from app.database import get_db
from app.dependencies import require_admin
from app.universities.repository import _escape_like

institutions_router = APIRouter()
resolve_router = APIRouter()

_SORT_COLUMNS: dict[str, Any] = {
    "aua_id": Institution.aua_id,
    "name": Institution.name,
    "abbreviation": Institution.abbreviation,
    "institution_type": Institution.institution_type,
    "ownership": Institution.ownership,
    "established_year": Institution.established_year,
    "verification_status": Institution.verification_status,
    "created_at": Institution.created_at,
    "updated_at": Institution.updated_at,
}

_ADMIN_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing bearer token"},
    403: {"model": ErrorResponse, "description": "Invalid bearer token"},
    413: {"model": ErrorResponse, "description": "Payload too large"},
    422: {"model": ErrorResponse, "description": "Validation failed"},
    429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
}


def _institution_load_options() -> list[Any]:
    return [
        selectinload(Institution.country),
        selectinload(Institution.campuses),
        selectinload(Institution.domains).selectinload(Domain.source),
        selectinload(Institution.accreditation_records).selectinload(AccreditationRecord.authority),
        selectinload(Institution.accreditation_records).selectinload(AccreditationRecord.source),
        selectinload(Institution.source_links).selectinload(InstitutionSource.source),
    ]


async def _find_institution(db: AsyncSession, identifier: str) -> Institution | None:
    cleaned = identifier.strip()
    if not cleaned:
        return None
    upper = cleaned.upper()
    query = select(Institution).options(*_institution_load_options())
    if AUA_ID_PATTERN.fullmatch(upper):
        result = await db.execute(query.where(Institution.aua_id == upper))
    else:
        result = await db.execute(
            query.where(or_(Institution.aua_id == upper, Institution.slug == cleaned.lower()))
        )
    return result.scalar_one_or_none()


def _matches_normalized_query(institution: Institution, norm_query: str) -> bool:
    if norm_query in institution.name_normalized:
        return True
    if institution.abbreviation and norm_query in normalize_search_text(institution.abbreviation):
        return True
    if any(norm_query in normalize_search_text(n) for n in (institution.alternative_names or [])):
        return True
    if any(norm_query in normalize_search_text(n) for n in (institution.former_names or [])):
        return True
    if any(norm_query in campus.city_normalized for campus in institution.campuses):
        return True
    return any(norm_query in dom.domain.lower() for dom in institution.domains)


@institutions_router.get(
    "",
    response_model=InstitutionListResponse,
    responses={422: {"model": ErrorResponse, "description": "Invalid filter parameter"}},
    summary="List canonical institutions",
    tags=["Institutions"],
)
async def list_institutions(
    filters: Annotated[InstitutionFilters, Query()],
    db: AsyncSession = Depends(get_db),
) -> InstitutionListResponse:
    """List African higher-education institutions with filtering, sorting, and pagination."""
    query = select(Institution).options(*_institution_load_options())

    if filters.is_active is not None:
        query = query.where(Institution.is_active == filters.is_active)
    if filters.country:
        query = query.join(Country, Institution.country_id == Country.id).where(
            Country.alpha2 == filters.country
        )
    if filters.institution_type:
        query = query.where(Institution.institution_type == filters.institution_type.value)
    if filters.ownership:
        query = query.where(Institution.ownership == filters.ownership.value)
    if filters.verification_status:
        query = query.where(Institution.verification_status == filters.verification_status.value)
    if filters.accreditation_status:
        query = query.where(
            exists(
                select(AccreditationRecord.id).where(
                    AccreditationRecord.institution_id == Institution.id,
                    AccreditationRecord.status == filters.accreditation_status.value,
                )
            )
        )
    if filters.city:
        norm_city = _escape_like(normalize_search_text(filters.city))
        query = query.where(
            exists(
                select(Campus.id).where(
                    Campus.institution_id == Institution.id,
                    Campus.city_normalized.ilike(f"%{norm_city}%", escape="\\"),
                )
            )
        )
    if filters.region:
        escaped_region = _escape_like(filters.region)
        query = query.where(
            exists(
                select(Campus.id).where(
                    Campus.institution_id == Institution.id,
                    Campus.region.ilike(f"%{escaped_region}%", escape="\\"),
                )
            )
        )
    if filters.has_verified_domain is not None:
        verified_exists = exists(
            select(Domain.id).where(
                Domain.institution_id == Institution.id,
                Domain.verification_status == DomainVerificationStatus.verified.value,
            )
        )
        query = query.where(verified_exists if filters.has_verified_domain else ~verified_exists)
    if filters.search:
        norm_q = _escape_like(normalize_search_text(filters.search))
        query = query.where(
            or_(
                Institution.name_normalized.ilike(f"%{norm_q}%", escape="\\"),
                Institution.abbreviation.ilike(f"%{norm_q}%", escape="\\"),
                exists(
                    select(Campus.id).where(
                        Campus.institution_id == Institution.id,
                        Campus.city_normalized.ilike(f"%{norm_q}%", escape="\\"),
                    )
                ),
                exists(
                    select(Domain.id).where(
                        Domain.institution_id == Institution.id,
                        Domain.domain.ilike(f"%{norm_q}%", escape="\\"),
                    )
                ),
            )
        )

    count_query = select(func.count()).select_from(query.subquery())
    total_count = int((await db.execute(count_query)).scalar() or 0)

    if filters.ordering:
        descending = filters.ordering.startswith("-")
        col_name = filters.ordering[1:] if descending else filters.ordering
        col = _SORT_COLUMNS[col_name]
        query = query.order_by(desc(col) if descending else asc(col))
    else:
        query = query.order_by(asc(Institution.name))

    query = query.offset((filters.page - 1) * filters.page_size).limit(filters.page_size)
    rows = (await db.execute(query)).scalars().all()

    total_pages = (total_count + filters.page_size - 1) // filters.page_size
    next_page = filters.page + 1 if filters.page < total_pages else None
    if total_pages == 0 or filters.page <= 1:
        prev_page = None
    elif filters.page > total_pages:
        prev_page = total_pages
    else:
        prev_page = filters.page - 1

    def page_url(page: int | None) -> str | None:
        if page is None:
            return None
        params: dict[str, str | int] = {"page": page, "page_size": filters.page_size}
        if filters.country:
            params["country"] = filters.country
        if filters.institution_type:
            params["institution_type"] = filters.institution_type.value
        if filters.ownership:
            params["ownership"] = filters.ownership.value
        if filters.accreditation_status:
            params["accreditation_status"] = filters.accreditation_status.value
        if filters.verification_status:
            params["verification_status"] = filters.verification_status.value
        if filters.city:
            params["city"] = filters.city
        if filters.region:
            params["region"] = filters.region
        if filters.has_verified_domain is not None:
            params["has_verified_domain"] = str(filters.has_verified_domain).lower()
        if filters.search:
            params["search"] = filters.search
        if filters.ordering:
            params["ordering"] = filters.ordering
        if filters.is_active is False:
            params["is_active"] = "false"
        return f"/api/v1/institutions?{urlencode(params)}"

    return InstitutionListResponse(
        data=[InstitutionOut.from_model(row) for row in rows],
        meta=PaginationMeta(
            count=total_count,
            page=filters.page,
            page_size=filters.page_size,
            total_pages=total_pages,
            next=page_url(next_page),
            previous=page_url(prev_page),
        ),
    )


@institutions_router.get(
    "/search",
    response_model=InstitutionListResponse,
    responses={422: {"model": ErrorResponse, "description": "Invalid search query"}},
    summary="Search institutions",
    tags=["Institutions"],
)
async def search_institutions(
    q: str = Query(..., min_length=1, max_length=100),
    country: str | None = Query(default=None, min_length=2, max_length=2),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> InstitutionListResponse:
    """Case-insensitive and accent-insensitive search across names, aliases, former names, cities, and domains."""
    norm_q = normalize_search_text(q)
    if not norm_q:
        return InstitutionListResponse(
            data=[],
            meta=PaginationMeta(
                count=0, page=page, page_size=page_size, total_pages=0, next=None, previous=None
            ),
        )

    query = (
        select(Institution)
        .options(*_institution_load_options())
        .where(Institution.is_active.is_(True))
        .order_by(asc(Institution.name))
    )
    if country:
        query = query.join(Country, Institution.country_id == Country.id).where(
            Country.alpha2 == country.strip().upper()
        )

    candidates = (await db.execute(query)).scalars().all()
    matched = [inst for inst in candidates if _matches_normalized_query(inst, norm_q)]

    total_count = len(matched)
    total_pages = (total_count + page_size - 1) // page_size
    start = (page - 1) * page_size
    page_slice = matched[start : start + page_size]

    next_page = page + 1 if page < total_pages else None
    if total_pages == 0 or page <= 1:
        prev_page = None
    elif page > total_pages:
        prev_page = total_pages
    else:
        prev_page = page - 1

    def page_url(target_page: int | None) -> str | None:
        if target_page is None:
            return None
        params: dict[str, str | int] = {"q": q, "page": target_page, "page_size": page_size}
        if country:
            params["country"] = country.strip().upper()
        return f"/api/v1/institutions/search?{urlencode(params)}"

    return InstitutionListResponse(
        data=[InstitutionOut.from_model(row) for row in page_slice],
        meta=PaginationMeta(
            count=total_count,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            next=page_url(next_page),
            previous=page_url(prev_page),
        ),
    )


@institutions_router.get(
    "/{identifier}",
    response_model=InstitutionDetailResponse,
    responses={404: {"model": ErrorResponse, "description": "Institution not found"}},
    summary="Retrieve institution by AUA ID or slug",
    tags=["Institutions"],
)
async def get_institution(
    identifier: str, db: AsyncSession = Depends(get_db)
) -> InstitutionDetailResponse | JSONResponse:
    """Return a single canonical institution by permanent AUA identifier or URL slug."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)
    return InstitutionDetailResponse(data=InstitutionOut.from_model(institution))


@institutions_router.get(
    "/{identifier}/campuses",
    response_model=CampusListResponse,
    responses={404: {"model": ErrorResponse, "description": "Institution not found"}},
    summary="List institution campuses",
    tags=["Institutions"],
)
async def get_institution_campuses(
    identifier: str, db: AsyncSession = Depends(get_db)
) -> CampusListResponse | JSONResponse:
    """List campuses belonging to the specified institution."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)
    return CampusListResponse(data=[CampusOut.model_validate(c) for c in institution.campuses])


@institutions_router.get(
    "/{identifier}/domains",
    response_model=DomainListResponse,
    responses={404: {"model": ErrorResponse, "description": "Institution not found"}},
    summary="List institution domains",
    tags=["Institutions"],
)
async def get_institution_domains(
    identifier: str, db: AsyncSession = Depends(get_db)
) -> DomainListResponse | JSONResponse:
    """List domains associated with the specified institution."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)
    return DomainListResponse(data=[DomainOut.from_model(d) for d in institution.domains])


@institutions_router.get(
    "/{identifier}/accreditation",
    response_model=AccreditationListResponse,
    responses={404: {"model": ErrorResponse, "description": "Institution not found"}},
    summary="List institution accreditation records",
    tags=["Institutions"],
)
async def get_institution_accreditation(
    identifier: str, db: AsyncSession = Depends(get_db)
) -> AccreditationListResponse | JSONResponse:
    """List regulatory accreditation records for the specified institution."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)
    return AccreditationListResponse(
        data=[AccreditationOut.from_model(a) for a in institution.accreditation_records]
    )


@institutions_router.get(
    "/{identifier}/sources",
    response_model=SourceListResponse,
    responses={404: {"model": ErrorResponse, "description": "Institution not found"}},
    summary="List institution provenance sources",
    tags=["Institutions"],
)
async def get_institution_sources(
    identifier: str, db: AsyncSession = Depends(get_db)
) -> SourceListResponse | JSONResponse:
    """List supporting data sources linked to the specified institution."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)
    sources = [
        SourceOut.model_validate(link.source)
        for link in institution.source_links
        if link.source is not None
    ]
    return SourceListResponse(data=sources)


@institutions_router.post(
    "",
    dependencies=[Depends(require_admin)],
    response_model=InstitutionDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        **_ADMIN_ERRORS,
        400: {"model": ErrorResponse, "description": "Unsupported country code"},
        409: {"model": ErrorResponse, "description": "Duplicate slug or domain"},
    },
    summary="Create canonical institution",
    tags=["Institutions"],
)
async def create_institution(
    payload: InstitutionCreateRequest, db: AsyncSession = Depends(get_db)
) -> InstitutionDetailResponse | JSONResponse:
    """Create a canonical institution with permanent AUA identifier. Requires admin bearer token."""
    if payload.country not in load_country_reference_map():
        return error_response(
            message=f"Unsupported African ISO country code: {payload.country}.",
            code=status.HTTP_400_BAD_REQUEST,
        )

    country = await ensure_country(db, payload.country)
    aua_id = await next_aua_id(db, country.alpha2)
    slug = slugify_institution(payload.name, country.alpha2)

    institution = Institution(
        aua_id=aua_id,
        slug=slug,
        name=payload.name,
        official_name=payload.official_name or payload.name,
        name_normalized=normalize_search_text(payload.name),
        abbreviation=payload.abbreviation,
        country_id=country.id,
        institution_type=payload.institution_type.value,
        ownership=payload.ownership.value,
        description=payload.description,
        established_year=payload.established_year,
        status=payload.status.value,
        verification_status=payload.verification_status.value,
        evidence_level=payload.evidence_level.value if payload.evidence_level else None,
        primary_website=payload.primary_website,
        logo_url=payload.logo_url,
        alternative_names=payload.alternative_names,
        former_names=payload.former_names,
        official_languages=payload.official_languages,
        emails=payload.emails,
        postal_address=payload.postal_address,
        social_urls=payload.social_urls,
        is_active=payload.status == InstitutionStatus.active,
    )
    db.add(institution)
    try:
        await db.flush()
        for c in payload.campuses:
            db.add(
                Campus(
                    institution_id=institution.id,
                    name=c.name,
                    campus_type=c.campus_type.value,
                    address=c.address,
                    city=c.city,
                    city_normalized=normalize_search_text(c.city),
                    region=c.region,
                    latitude=c.latitude,
                    longitude=c.longitude,
                    is_main_campus=c.is_main_campus,
                    status=c.status.value,
                )
            )
        for d in payload.domains:
            db.add(
                Domain(
                    institution_id=institution.id,
                    domain=d.domain,
                    domain_type=d.domain_type.value,
                    verification_status=d.verification_status.value,
                    is_primary=d.is_primary,
                )
            )
        if country.coverage_status == CoverageStatus.not_started.value:
            country.coverage_status = CoverageStatus.published.value
        db.add(
            ChangeLog(
                entity_type="institution",
                entity_id=institution.aua_id,
                institution_id=institution.id,
                field_name="record",
                previous_value=None,
                new_value=institution.name,
                actor="admin_api",
                review_status=ReviewStatus.approved.value,
                is_public=True,
            )
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return error_response(
            message="An institution with this slug or duplicate domain already exists.",
            code=status.HTTP_409_CONFLICT,
        )

    loaded = await _find_institution(db, institution.aua_id)
    if loaded is None:
        return error_response(
            message="Failed to reload created institution.",
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return InstitutionDetailResponse(data=InstitutionOut.from_model(loaded))


@institutions_router.patch(
    "/{identifier}",
    dependencies=[Depends(require_admin)],
    response_model=InstitutionDetailResponse,
    responses={
        **_ADMIN_ERRORS,
        404: {"model": ErrorResponse, "description": "Institution not found"},
        409: {"model": ErrorResponse, "description": "Conflicting update"},
    },
    summary="Update canonical institution",
    tags=["Institutions"],
)
async def update_institution(
    identifier: str, payload: InstitutionUpdateRequest, db: AsyncSession = Depends(get_db)
) -> InstitutionDetailResponse | JSONResponse:
    """Partially update an existing canonical institution while preserving its permanent AUA ID."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)

    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        new_val = value.value if hasattr(value, "value") else value
        old_val = getattr(institution, key)
        if old_val != new_val:
            db.add(
                ChangeLog(
                    entity_type="institution",
                    entity_id=institution.aua_id,
                    institution_id=institution.id,
                    field_name=key,
                    previous_value=str(old_val) if old_val is not None else None,
                    new_value=str(new_val) if new_val is not None else None,
                    actor="admin_api",
                    review_status=ReviewStatus.approved.value,
                    is_public=True,
                )
            )
            setattr(institution, key, new_val)

    if "name" in updates and institution.name:
        institution.name_normalized = normalize_search_text(institution.name)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        return error_response(
            message="Institution update conflicted with an existing unique record.",
            code=status.HTTP_409_CONFLICT,
        )

    reloaded = await _find_institution(db, institution.aua_id)
    if reloaded is None:
        return error_response(
            message="Failed to reload updated institution.",
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    return InstitutionDetailResponse(data=InstitutionOut.from_model(reloaded))


@institutions_router.post(
    "/{identifier}/campuses",
    dependencies=[Depends(require_admin)],
    response_model=CampusDetailResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        **_ADMIN_ERRORS,
        404: {"model": ErrorResponse, "description": "Institution not found"},
    },
    summary="Add campus to institution",
    tags=["Institutions"],
)
async def add_institution_campus(
    identifier: str, payload: CampusCreateRequest, db: AsyncSession = Depends(get_db)
) -> CampusDetailResponse | JSONResponse:
    """Attach a new campus record to an existing institution. Requires admin bearer token."""
    institution = await _find_institution(db, identifier)
    if institution is None:
        return error_response(message="Institution not found.", code=status.HTTP_404_NOT_FOUND)

    campus = Campus(
        institution_id=institution.id,
        name=payload.name,
        campus_type=payload.campus_type.value,
        address=payload.address,
        city=payload.city,
        city_normalized=normalize_search_text(payload.city),
        region=payload.region,
        latitude=payload.latitude,
        longitude=payload.longitude,
        is_main_campus=payload.is_main_campus,
        status=payload.status.value,
    )
    db.add(campus)
    await db.flush()
    db.add(
        ChangeLog(
            entity_type="campus",
            entity_id=campus.id,
            institution_id=institution.id,
            field_name="campus_added",
            previous_value=None,
            new_value=f"{campus.name} ({campus.city})",
            actor="admin_api",
            review_status=ReviewStatus.approved.value,
            is_public=True,
        )
    )
    await db.commit()
    await db.refresh(campus)
    return CampusDetailResponse(data=CampusOut.model_validate(campus))


@resolve_router.get(
    "/{identifier}",
    response_model=ResolutionResponse,
    responses={404: {"model": ErrorResponse, "description": "Identifier could not be resolved"}},
    summary="Resolve institutional identifier",
    tags=["Resolution"],
)
async def resolve_identifier(
    identifier: str, db: AsyncSession = Depends(get_db)
) -> ResolutionResponse | JSONResponse:
    """Resolve permanent AUA IDs, slugs, external identifiers, former names, and historical mergers."""
    cleaned = identifier.strip()
    if not cleaned:
        return error_response(
            message="Identifier must not be empty.", code=status.HTTP_404_NOT_FOUND
        )

    matched_by: str | None = None
    institution: Institution | None = None
    upper = cleaned.upper()

    # 1. Exact permanent AUA ID
    if AUA_ID_PATTERN.fullmatch(upper):
        institution = (
            await db.execute(
                select(Institution)
                .options(*_institution_load_options())
                .where(Institution.aua_id == upper)
            )
        ).scalar_one_or_none()
        if institution is not None:
            matched_by = "aua_id"

    # 2. URL slug
    if institution is None:
        institution = (
            await db.execute(
                select(Institution)
                .options(*_institution_load_options())
                .where(Institution.slug == cleaned.lower())
            )
        ).scalar_one_or_none()
        if institution is not None:
            matched_by = "slug"

    # 3. External/recognised identifier (scheme:value or value)
    if institution is None:
        if ":" in cleaned:
            scheme, value = cleaned.split(":", 1)
            ext_stmt = select(InstitutionIdentifier).where(
                InstitutionIdentifier.scheme == scheme.strip().lower(),
                InstitutionIdentifier.identifier_value == value.strip(),
            )
        else:
            ext_stmt = select(InstitutionIdentifier).where(
                InstitutionIdentifier.identifier_value == cleaned
            )
        ext = (await db.execute(ext_stmt)).scalar_one_or_none()
        if ext is not None:
            institution = (
                await db.execute(
                    select(Institution)
                    .options(*_institution_load_options())
                    .where(Institution.id == ext.institution_id)
                )
            ).scalar_one_or_none()
            if institution is not None:
                matched_by = "external_identifier"

    # 4. Exact former name match (accent-insensitive)
    if institution is None:
        norm_target = normalize_search_text(cleaned)
        all_insts = (
            (await db.execute(select(Institution).options(*_institution_load_options())))
            .scalars()
            .all()
        )
        for candidate in all_insts:
            if any(
                normalize_search_text(former) == norm_target
                for former in (candidate.former_names or [])
            ):
                institution = candidate
                matched_by = "former_name"
                break

    if institution is None or matched_by is None:
        return error_response(
            message=f"No institution matched identifier {cleaned!r}.",
            code=status.HTTP_404_NOT_FOUND,
        )

    # Follow explicit merger relationship if this record merged into a successor
    merger = (
        await db.execute(
            select(InstitutionMerger).where(
                InstitutionMerger.source_institution_id == institution.id
            )
        )
    ).scalar_one_or_none()
    if merger is not None:
        target = (
            await db.execute(
                select(Institution)
                .options(*_institution_load_options())
                .where(Institution.id == merger.target_institution_id)
            )
        ).scalar_one_or_none()
        if target is not None:
            return ResolutionResponse(
                data=ResolutionOut(
                    query=cleaned,
                    matched_by="merger",
                    institution=InstitutionOut.from_model(target),
                    merged_into=target.aua_id,
                    merger_notes=merger.notes,
                )
            )

    return ResolutionResponse(
        data=ResolutionOut(
            query=cleaned,
            matched_by=matched_by,  # type: ignore[arg-type]
            institution=InstitutionOut.from_model(institution),
        )
    )
