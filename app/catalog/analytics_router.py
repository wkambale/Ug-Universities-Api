from __future__ import annotations

import csv
import io
import math
from datetime import UTC, date, datetime, time
from typing import Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.catalog.discovery_router import _get_country_by_code
from app.catalog.institutions_router import _institution_load_options
from app.catalog.models import Campus, ChangeLog, Country, Institution
from app.catalog.schemas import (
    DATASET_VERSION,
    ApiMeta,
    CountrySummary,
    InstitutionOut,
    PaginationMeta,
)
from app.core.responses import ErrorResponse, error_response
from app.database import get_db
from app.universities.repository import _escape_like
from app.universities.router import _sanitize_csv_cell

geo_router = APIRouter()
changes_router = APIRouter()
export_router = APIRouter()

DATA_ATTRIBUTION = (
    "African Universities API (https://github.com/wkambale/africa-universities-api) - CC BY 4.0"
)
DATA_LICENSE = "CC BY 4.0"
_EARTH_RADIUS_KM = 6371.0088


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometres between two WGS84 points."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


class GeoInstitutionOut(BaseModel):
    id: str
    slug: str
    name: str
    abbreviation: str | None = None
    country: CountrySummary
    institution_type: str
    ownership: str
    city: str
    latitude: float
    longitude: float


class GeoInstitutionListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[GeoInstitutionOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class GeoCampusOut(BaseModel):
    id: str
    institution_id: str
    institution_name: str
    campus_name: str
    campus_type: str
    is_main_campus: bool
    city: str
    region: str | None = None
    country: CountrySummary
    latitude: float
    longitude: float


class GeoCampusListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[GeoCampusOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class NearbyCampusOut(GeoCampusOut):
    distance_km: float


class NearbyCampusListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[NearbyCampusOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class ChangeLogOut(BaseModel):
    id: str
    entity_type: str
    entity_id: str
    field_name: str
    previous_value: str | None = None
    new_value: str | None = None
    changed_at: datetime
    review_status: str


class ChangeLogListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[ChangeLogOut]
    meta: PaginationMeta


class ExportMeta(ApiMeta):
    generated_at: datetime
    record_count: int
    license: str = DATA_LICENSE
    attribution: str = DATA_ATTRIBUTION
    country: str | None = None


class VersionedExportJsonResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[InstitutionOut]
    meta: ExportMeta


@geo_router.get(
    "/institutions",
    response_model=GeoInstitutionListResponse,
    summary="Geographic coordinates for institutions",
    tags=["Geo"],
)
async def geo_institutions(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    db: AsyncSession = Depends(get_db),
) -> GeoInstitutionListResponse:
    """Return active canonical institutions with main-campus WGS84 coordinates."""
    query = (
        select(Campus)
        .join(Institution, Campus.institution_id == Institution.id)
        .join(Country, Institution.country_id == Country.id)
        .options(selectinload(Campus.institution).selectinload(Institution.country))
        .where(
            Institution.is_active.is_(True),
            Campus.is_main_campus.is_(True),
            Campus.latitude.isnot(None),
            Campus.longitude.isnot(None),
        )
        .order_by(asc(Institution.name))
    )
    if country:
        query = query.where(Country.alpha2 == country.strip().upper())

    rows = (await db.execute(query)).scalars().all()
    items = [
        GeoInstitutionOut(
            id=row.institution.aua_id,
            slug=row.institution.slug,
            name=row.institution.name,
            abbreviation=row.institution.abbreviation,
            country=CountrySummary.from_model(row.institution.country),
            institution_type=row.institution.institution_type,
            ownership=row.institution.ownership,
            city=row.city,
            latitude=float(row.latitude),  # type: ignore[arg-type]
            longitude=float(row.longitude),  # type: ignore[arg-type]
        )
        for row in rows
        if row.latitude is not None and row.longitude is not None
    ]
    return GeoInstitutionListResponse(data=items)


@geo_router.get(
    "/campuses",
    response_model=GeoCampusListResponse,
    summary="Geographic coordinates for campuses",
    tags=["Geo"],
)
async def geo_campuses(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    city: str | None = Query(default=None, max_length=100),
    db: AsyncSession = Depends(get_db),
) -> GeoCampusListResponse:
    """Return active campuses with WGS84 coordinates across all institutions."""
    query = (
        select(Campus)
        .join(Institution, Campus.institution_id == Institution.id)
        .join(Country, Institution.country_id == Country.id)
        .options(selectinload(Campus.institution).selectinload(Institution.country))
        .where(
            Institution.is_active.is_(True),
            Campus.latitude.isnot(None),
            Campus.longitude.isnot(None),
        )
        .order_by(asc(Institution.name), asc(Campus.name))
    )
    if country:
        query = query.where(Country.alpha2 == country.strip().upper())
    if city:
        query = query.where(Campus.city.ilike(f"%{_escape_like(city.strip())}%", escape="\\"))

    rows = (await db.execute(query)).scalars().all()
    items = [
        GeoCampusOut(
            id=row.id,
            institution_id=row.institution.aua_id,
            institution_name=row.institution.name,
            campus_name=row.name,
            campus_type=row.campus_type,
            is_main_campus=row.is_main_campus,
            city=row.city,
            region=row.region,
            country=CountrySummary.from_model(row.institution.country),
            latitude=float(row.latitude),
            longitude=float(row.longitude),
        )
        for row in rows
        if row.latitude is not None and row.longitude is not None
    ]
    return GeoCampusListResponse(data=items)


@geo_router.get(
    "/nearby",
    response_model=NearbyCampusListResponse,
    responses={422: {"model": ErrorResponse, "description": "Invalid coordinate or radius"}},
    summary="Find nearby campuses",
    tags=["Geo"],
)
async def geo_nearby(
    lat: float = Query(..., ge=-90.0, le=90.0, allow_inf_nan=False),
    lng: float = Query(..., ge=-180.0, le=180.0, allow_inf_nan=False),
    radius_km: float = Query(default=50.0, gt=0.0, le=1000.0, allow_inf_nan=False),
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> NearbyCampusListResponse:
    """Return active campuses within radius_km of (lat, lng), ordered by distance ascending."""
    lat_delta = radius_km / 111.045
    cos_lat = max(0.01, math.cos(math.radians(lat)))
    lng_delta = min(180.0, radius_km / (111.045 * cos_lat))

    query = (
        select(Campus)
        .join(Institution, Campus.institution_id == Institution.id)
        .options(selectinload(Campus.institution).selectinload(Institution.country))
        .where(
            Institution.is_active.is_(True),
            Campus.latitude.isnot(None),
            Campus.longitude.isnot(None),
            Campus.latitude >= max(-90.0, lat - lat_delta),
            Campus.latitude <= min(90.0, lat + lat_delta),
            Campus.longitude >= max(-180.0, lng - lng_delta),
            Campus.longitude <= min(180.0, lng + lng_delta),
        )
    )
    rows = (await db.execute(query)).scalars().all()

    nearby: list[NearbyCampusOut] = []
    for row in rows:
        if row.latitude is None or row.longitude is None:
            continue
        dist = _haversine_km(lat, lng, row.latitude, row.longitude)
        if dist <= radius_km:
            nearby.append(
                NearbyCampusOut(
                    id=row.id,
                    institution_id=row.institution.aua_id,
                    institution_name=row.institution.name,
                    campus_name=row.name,
                    campus_type=row.campus_type,
                    is_main_campus=row.is_main_campus,
                    city=row.city,
                    region=row.region,
                    country=CountrySummary.from_model(row.institution.country),
                    latitude=row.latitude,
                    longitude=row.longitude,
                    distance_km=round(dist, 3),
                )
            )

    nearby.sort(key=lambda item: (item.distance_km, item.institution_name))
    return NearbyCampusListResponse(data=nearby[:limit])


@changes_router.get(
    "",
    response_model=ChangeLogListResponse,
    summary="Public data change feed",
    tags=["Changes"],
)
async def list_changes(
    since: date | None = Query(default=None),
    entity_type: str | None = Query(default=None, max_length=40),
    institution: str | None = Query(default=None, max_length=64),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> ChangeLogListResponse:
    """List public institutional, domain, campus, and accreditation changes."""
    query = select(ChangeLog).where(ChangeLog.is_public.is_(True))
    if since is not None:
        since_dt = datetime.combine(since, time.min, tzinfo=UTC)
        query = query.where(ChangeLog.changed_at >= since_dt)
    if entity_type:
        query = query.where(ChangeLog.entity_type == entity_type.strip().lower())
    if institution:
        query = query.where(ChangeLog.entity_id == institution.strip().upper())

    total_count = int(
        (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0
    )
    rows = (
        (
            await db.execute(
                query.order_by(desc(ChangeLog.changed_at))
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
        if since is not None:
            params["since"] = since.isoformat()
        if entity_type:
            params["entity_type"] = entity_type.strip().lower()
        if institution:
            params["institution"] = institution.strip().upper()
        return f"/api/v1/changes?{urlencode(params)}"

    items = [
        ChangeLogOut(
            id=row.id,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            field_name=row.field_name,
            previous_value=row.previous_value,
            new_value=row.new_value,
            changed_at=row.changed_at,
            review_status=row.review_status,
        )
        for row in rows
    ]

    return ChangeLogListResponse(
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


async def _load_institutions_for_export(
    db: AsyncSession, *, country_alpha2: str | None = None, is_active: bool | None = True
) -> list[InstitutionOut]:
    query = (
        select(Institution)
        .join(Country, Institution.country_id == Country.id)
        .options(*_institution_load_options())
        .order_by(asc(Country.alpha2), asc(Institution.aua_id))
    )
    if country_alpha2:
        query = query.where(Country.alpha2 == country_alpha2)
    if is_active is not None:
        query = query.where(Institution.is_active == is_active)
    rows = (await db.execute(query)).scalars().all()
    return [InstitutionOut.from_model(row) for row in rows]


def _render_csv_export(
    items: list[InstitutionOut], *, filename: str, generated_at: datetime
) -> StreamingResponse:
    output = io.StringIO()
    fieldnames = [
        "id",
        "slug",
        "name",
        "official_name",
        "abbreviation",
        "country_code",
        "country_name",
        "institution_type",
        "ownership",
        "established_year",
        "status",
        "verification_status",
        "primary_website",
        "main_campus_city",
        "latitude",
        "longitude",
        "domains",
        "is_active",
        "dataset_version",
        "generated_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    generated_iso = generated_at.isoformat()

    for inst in items:
        main_campus = next((c for c in inst.campuses if c.is_main_campus), None)
        if main_campus is None and inst.campuses:
            main_campus = inst.campuses[0]
        raw_row: dict[str, object] = {
            "id": inst.id,
            "slug": inst.slug,
            "name": inst.name,
            "official_name": inst.official_name,
            "abbreviation": inst.abbreviation,
            "country_code": inst.country.code,
            "country_name": inst.country.name,
            "institution_type": inst.institution_type,
            "ownership": inst.ownership,
            "established_year": inst.established_year,
            "status": inst.status,
            "verification_status": inst.verification_status,
            "primary_website": inst.primary_website,
            "main_campus_city": main_campus.city if main_campus else None,
            "latitude": main_campus.latitude if main_campus else None,
            "longitude": main_campus.longitude if main_campus else None,
            "domains": ";".join(d.domain for d in inst.domains),
            "is_active": inst.is_active,
            "dataset_version": DATASET_VERSION,
            "generated_at": generated_iso,
        }
        writer.writerow({k: _sanitize_csv_cell(v) for k, v in raw_row.items()})

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "X-Dataset-Version": DATASET_VERSION,
            "X-Generated-At": generated_iso,
            "X-Data-Attribution": DATA_ATTRIBUTION,
        },
    )


def _render_json_export(
    items: list[InstitutionOut],
    *,
    filename: str,
    generated_at: datetime,
    country_code: str | None = None,
) -> JSONResponse:
    payload = VersionedExportJsonResponse(
        data=items,
        meta=ExportMeta(
            generated_at=generated_at,
            record_count=len(items),
            country=country_code,
        ),
    )
    return JSONResponse(
        content=jsonable_encoder(payload),
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "X-Dataset-Version": DATASET_VERSION,
            "X-Generated-At": generated_at.isoformat(),
            "X-Data-Attribution": DATA_ATTRIBUTION,
        },
    )


@export_router.get(
    "/json",
    response_model=VersionedExportJsonResponse,
    responses={429: {"model": ErrorResponse, "description": "Rate limit exceeded"}},
    summary="Export canonical dataset as JSON",
    tags=["Exports"],
)
async def export_canonical_json(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    is_active: bool | None = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """Download the versioned canonical dataset as JSON with attribution metadata."""
    country_code = country.strip().upper() if country else None
    items = await _load_institutions_for_export(
        db, country_alpha2=country_code, is_active=is_active
    )
    suffix = f"_{country_code.lower()}" if country_code else ""
    return _render_json_export(
        items,
        filename=f"african_universities{suffix}_v{DATASET_VERSION}.json",
        generated_at=datetime.now(UTC),
        country_code=country_code,
    )


@export_router.get(
    "/csv",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/csv": {"schema": {"type": "string"}}},
            "description": "Formula-safe versioned CSV attachment",
        },
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
    },
    summary="Export canonical dataset as CSV",
    tags=["Exports"],
)
async def export_canonical_csv(
    country: str | None = Query(default=None, min_length=2, max_length=2),
    is_active: bool | None = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Download the versioned canonical dataset as a formula-safe CSV attachment."""
    country_code = country.strip().upper() if country else None
    items = await _load_institutions_for_export(
        db, country_alpha2=country_code, is_active=is_active
    )
    suffix = f"_{country_code.lower()}" if country_code else ""
    return _render_csv_export(
        items,
        filename=f"african_universities{suffix}_v{DATASET_VERSION}.csv",
        generated_at=datetime.now(UTC),
    )


@export_router.get(
    "/countries/{code}",
    response_model=VersionedExportJsonResponse,
    responses={
        404: {"model": ErrorResponse, "description": "Country not found"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
    },
    summary="Export country-specific dataset",
    tags=["Exports"],
)
async def export_country_dataset(
    code: str,
    export_format: Literal["json", "csv"] = Query(default="json", alias="format"),
    is_active: bool | None = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> JSONResponse | StreamingResponse:
    """Download a country-specific versioned JSON or CSV dataset attachment."""
    country = await _get_country_by_code(db, code)
    if country is None:
        return error_response(message="Country not found.", code=status.HTTP_404_NOT_FOUND)

    items = await _load_institutions_for_export(
        db, country_alpha2=country.alpha2, is_active=is_active
    )
    generated_at = datetime.now(UTC)
    if export_format == "csv":
        return _render_csv_export(
            items,
            filename=f"african_universities_{country.alpha2.lower()}_v{DATASET_VERSION}.csv",
            generated_at=generated_at,
        )
    return _render_json_export(
        items,
        filename=f"african_universities_{country.alpha2.lower()}_v{DATASET_VERSION}.json",
        generated_at=generated_at,
        country_code=country.alpha2,
    )
