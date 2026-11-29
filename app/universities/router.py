import csv
import io
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.responses import (
    CountByTypeResponse,
    ErrorResponse,
    MessageResponse,
    StringListResponse,
    error_response,
    success_response,
)
from app.database import get_db
from app.dependencies import require_admin
from app.universities.filters import UniversityFilters
from app.universities.repository import UniversityRepository
from app.universities.schemas import (
    UniversityCreate,
    UniversityDataListResponse,
    UniversityGeo,
    UniversityGeoListResponse,
    UniversityListResponse,
    UniversityOut,
    UniversityResponse,
    UniversityType,
    UniversityUpdate,
)

router = APIRouter()

_ADMIN_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing bearer token"},
    403: {"model": ErrorResponse, "description": "Invalid bearer token"},
    413: {"model": ErrorResponse, "description": "Request payload too large"},
    422: {"model": ErrorResponse, "description": "Validation failed"},
    429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
}

_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def _sanitize_csv_cell(value: object) -> object:
    """Neutralize leading spreadsheet formula characters in exported string cells."""
    if not isinstance(value, str) or not value:
        return value
    if value.startswith(_CSV_FORMULA_PREFIXES) or value.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return f"'{value}"
    return value


@router.get(
    "/",
    response_model=UniversityListResponse,
    responses={422: {"model": ErrorResponse, "description": "Invalid query parameter"}},
    summary="List universities",
    tags=["Universities"],
)
async def list_universities(
    filters: Annotated[UniversityFilters, Query()],
    db: AsyncSession = Depends(get_db),
) -> UniversityListResponse:
    """List all universities with pagination and filtering."""
    repo = UniversityRepository(db)
    universities, total_count = await repo.get_all(filters)

    # Calculate pagination info
    total_pages = (total_count + filters.page_size - 1) // filters.page_size
    next_page = filters.page + 1 if filters.page < total_pages else None
    if total_pages == 0 or filters.page <= 1:
        prev_page = None
    elif filters.page > total_pages:
        prev_page = total_pages
    else:
        prev_page = filters.page - 1

    def get_url(page: int | None) -> str | None:
        if page is None:
            return None
        params: dict[str, str | int] = {
            "page": page,
            "page_size": filters.page_size,
        }
        if filters.type is not None:
            params["type"] = filters.type.value
        if filters.location is not None:
            params["location"] = filters.location
        if filters.search is not None:
            params["search"] = filters.search
        if filters.ordering is not None:
            params["ordering"] = filters.ordering
        if filters.is_active is False:
            params["is_active"] = "false"
        return f"/api/v1/universities/?{urlencode(params)}"

    return UniversityListResponse(
        count=total_count,
        page=filters.page,
        page_size=filters.page_size,
        total_pages=total_pages,
        next=get_url(next_page),
        previous=get_url(prev_page),
        results=[UniversityOut.model_validate(u) for u in universities],
    )


@router.get(
    "/geo",
    response_model=UniversityGeoListResponse,
    summary="Universities for map",
    tags=["Universities"],
)
async def geo_universities(db: AsyncSession = Depends(get_db)) -> UniversityGeoListResponse:
    """Return all active universities with latitude and longitude for map rendering."""
    repo = UniversityRepository(db)
    universities = await repo.get_geo()
    return UniversityGeoListResponse(data=[UniversityGeo.model_validate(u) for u in universities])


@router.get(
    "/domains",
    response_model=StringListResponse,
    summary="All domains",
    tags=["Universities"],
)
async def list_domains(db: AsyncSession = Depends(get_db)) -> StringListResponse:
    """Distinct list of all university domains."""
    repo = UniversityRepository(db)
    domains = await repo.get_domains()
    return StringListResponse(data=domains)


@router.get(
    "/locations",
    response_model=StringListResponse,
    summary="Distinct locations",
    tags=["Universities"],
)
async def list_locations(db: AsyncSession = Depends(get_db)) -> StringListResponse:
    """Distinct list of all university locations."""
    repo = UniversityRepository(db)
    locations = await repo.get_locations()
    return StringListResponse(data=locations)


@router.get(
    "/types",
    response_model=StringListResponse,
    summary="Valid types",
    tags=["Universities"],
)
async def list_types() -> StringListResponse:
    """Enum of valid university type values."""
    return StringListResponse(data=[t.value for t in UniversityType])


@router.get(
    "/count",
    response_model=CountByTypeResponse,
    summary="Count by type",
    tags=["Universities"],
)
async def count_universities(db: AsyncSession = Depends(get_db)) -> CountByTypeResponse:
    """Returns total counts of active universities broken down by type."""
    repo = UniversityRepository(db)
    counts = await repo.get_count_by_type()
    return CountByTypeResponse(data=counts)


@router.get(
    "/export/json",
    response_model=UniversityDataListResponse,
    responses={429: {"model": ErrorResponse, "description": "Rate limit exceeded"}},
    summary="Export all as JSON",
    tags=["Universities"],
)
async def export_json(
    is_active: bool | None = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> JSONResponse:
    """Download the university dataset as a JSON attachment."""
    repo = UniversityRepository(db)
    universities = await repo.get_all_for_export(is_active=is_active)
    results = [UniversityOut.model_validate(u).model_dump(mode="json") for u in universities]
    response = success_response(results)
    response.headers["Content-Disposition"] = "attachment; filename=uganda_universities.json"
    return response


@router.get(
    "/export/csv",
    response_class=StreamingResponse,
    responses={
        200: {
            "content": {"text/csv": {"schema": {"type": "string"}}},
            "description": "Formula-safe CSV attachment",
        },
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
    },
    summary="Export all as CSV",
    tags=["Universities"],
)
async def export_csv(
    is_active: bool | None = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Download the university dataset as a formula-safe CSV attachment."""
    repo = UniversityRepository(db)
    universities = await repo.get_all_for_export(is_active=is_active)

    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=[
            "id",
            "name",
            "abbrev",
            "location",
            "type",
            "domains",
            "web_pages",
            "latitude",
            "longitude",
            "established",
            "logo_url",
            "alpha_two_code",
            "alpha_three_code",
            "country",
            "is_active",
            "created_at",
            "updated_at",
        ],
    )
    writer.writeheader()
    for u in universities:
        data = UniversityOut.model_validate(u).model_dump(mode="json")
        data["domains"] = ";".join(data["domains"])
        data["web_pages"] = ";".join(data["web_pages"])
        safe_row = {key: _sanitize_csv_cell(val) for key, val in data.items()}
        writer.writerow(safe_row)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=uganda_universities.csv"},
    )


@router.get(
    "/{id}",
    response_model=UniversityResponse,
    responses={
        404: {"model": ErrorResponse, "description": "University not found"},
        422: {"model": ErrorResponse, "description": "Invalid university ID"},
    },
    summary="Retrieve university",
    tags=["Universities"],
)
async def get_university(
    id: int, db: AsyncSession = Depends(get_db)
) -> UniversityResponse | JSONResponse:
    """Single university by ID."""
    repo = UniversityRepository(db)
    university = await repo.get_by_id(id)
    if not university:
        return error_response(message="University not found", code=status.HTTP_404_NOT_FOUND)
    return UniversityResponse(data=UniversityOut.model_validate(university))


# Write endpoints (admin token required)


@router.post(
    "/",
    dependencies=[Depends(require_admin)],
    response_model=UniversityResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        **_ADMIN_ERROR_RESPONSES,
        409: {"model": ErrorResponse, "description": "Duplicate university name"},
    },
    summary="Create university",
    tags=["Universities"],
)
async def create_university(
    data: UniversityCreate, db: AsyncSession = Depends(get_db)
) -> UniversityResponse | JSONResponse:
    """Create a new university record. Requires admin bearer token."""
    repo = UniversityRepository(db)
    try:
        university = await repo.create(data)
    except IntegrityError:
        return error_response(
            message="A university with this name already exists.",
            code=status.HTTP_409_CONFLICT,
        )
    return UniversityResponse(data=UniversityOut.model_validate(university))


@router.put(
    "/{id}",
    dependencies=[Depends(require_admin)],
    response_model=UniversityResponse,
    responses={
        **_ADMIN_ERROR_RESPONSES,
        404: {"model": ErrorResponse, "description": "University not found"},
        409: {"model": ErrorResponse, "description": "Duplicate university name"},
    },
    summary="Full update university",
    tags=["Universities"],
)
async def update_university_full(
    id: int, data: UniversityCreate, db: AsyncSession = Depends(get_db)
) -> UniversityResponse | JSONResponse:
    """Full replacement of an existing university. Requires admin bearer token."""
    repo = UniversityRepository(db)
    try:
        university = await repo.replace(id, data)
    except IntegrityError:
        return error_response(
            message="A university with this name already exists.",
            code=status.HTTP_409_CONFLICT,
        )
    if not university:
        return error_response(message="University not found", code=status.HTTP_404_NOT_FOUND)
    return UniversityResponse(data=UniversityOut.model_validate(university))


@router.patch(
    "/{id}",
    dependencies=[Depends(require_admin)],
    response_model=UniversityResponse,
    responses={
        **_ADMIN_ERROR_RESPONSES,
        404: {"model": ErrorResponse, "description": "University not found"},
        409: {"model": ErrorResponse, "description": "Duplicate university name"},
    },
    summary="Partial update university",
    tags=["Universities"],
)
async def update_university_partial(
    id: int, data: UniversityUpdate, db: AsyncSession = Depends(get_db)
) -> UniversityResponse | JSONResponse:
    """Partial update of an existing university. Requires admin bearer token."""
    repo = UniversityRepository(db)
    try:
        university = await repo.update(id, data)
    except IntegrityError:
        return error_response(
            message="A university with this name already exists.",
            code=status.HTTP_409_CONFLICT,
        )
    if not university:
        return error_response(message="University not found", code=status.HTTP_404_NOT_FOUND)
    return UniversityResponse(data=UniversityOut.model_validate(university))


@router.delete(
    "/{id}",
    dependencies=[Depends(require_admin)],
    response_model=MessageResponse,
    responses={
        **_ADMIN_ERROR_RESPONSES,
        404: {"model": ErrorResponse, "description": "University not found"},
    },
    summary="Soft-delete university",
    tags=["Universities"],
)
async def delete_university(
    id: int, db: AsyncSession = Depends(get_db)
) -> MessageResponse | JSONResponse:
    """Soft-delete a university by setting its is_active flag to False. Requires admin bearer token."""
    repo = UniversityRepository(db)
    success = await repo.delete(id)
    if not success:
        return error_response(message="University not found", code=status.HTTP_404_NOT_FOUND)
    return MessageResponse(message="University soft-deleted successfully")
