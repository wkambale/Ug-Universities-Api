import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.catalog import models as _catalog_models  # noqa: F401
from app.catalog.analytics_router import changes_router, export_router, geo_router
from app.catalog.discovery_router import (
    accreditation_router,
    countries_router,
    domains_router,
)
from app.catalog.institutions_router import institutions_router, resolve_router
from app.config import settings
from app.core.caching import ConditionalCacheMiddleware
from app.core.exceptions import (
    global_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.core.health import router as health_router
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.core.responses import ErrorResponse, error_response
from app.core.security import RateLimitMiddleware, RequestSizeLimitMiddleware
from app.database import Base, engine
from app.stats.router import router as stats_router
from app.universities.router import router as universities_router

configure_logging(settings.ENVIRONMENT)
logger = logging.getLogger("uvicorn.error")

PORTAL_PATH = Path(__file__).resolve().parent.parent / "index.html"

_DOCS_PATHS = frozenset({"/docs", "/redoc", "/docs/oauth2-redirect"})
_API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
_DOCS_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "img-src 'self' data: https://fastapi.tiangolo.com https://cdn.jsdelivr.net; "
    "font-src 'self' https://fonts.gstatic.com; "
    "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
)
_PORTAL_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline'; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "connect-src 'self' http: https:; "
    "frame-ancestors 'none'; base-uri 'self'; object-src 'none'"
)
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Inject security-related HTTP headers on every response."""

    async def dispatch(self, request: Request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
        if request.url.path in _DOCS_PATHS:
            csp = _DOCS_CSP
        elif request.url.path == "/portal":
            csp = _PORTAL_CSP
        else:
            csp = _API_CSP
        response.headers["Content-Security-Policy"] = csp
        if request.method in _WRITE_METHODS:
            response.headers["Cache-Control"] = "no-store"
            response.headers["Pragma"] = "no-cache"
        if settings.ENVIRONMENT == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


# Lifespan
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Auto-create tables in non-production environments; use Alembic migrations in production
    if settings.ENVIRONMENT != "production":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


class RootResponse(BaseModel):
    name: str
    version: str
    docs: str
    redoc: str
    portal: str
    institutions: str
    universities: str
    stats: str


# App factory
app = FastAPI(
    title="African Universities API",
    version="2.0.0",
    description="Open-data REST API providing verified institutional, geographic, domain, and accreditation data for universities across Africa.",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "If-None-Match", "X-Request-ID"],
    expose_headers=[
        "Content-Disposition",
        "ETag",
        "X-Request-ID",
        "X-Dataset-Version",
        "X-Generated-At",
        "X-Data-Attribution",
    ],
    max_age=600,
)
app.add_middleware(ConditionalCacheMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)

app.add_exception_handler(Exception, global_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# Routers
app.include_router(institutions_router, prefix="/api/v1/institutions", tags=["Institutions"])
app.include_router(resolve_router, prefix="/api/v1/resolve", tags=["Resolution"])
app.include_router(countries_router, prefix="/api/v1/countries", tags=["Countries"])
app.include_router(domains_router, prefix="/api/v1/domains", tags=["Domains"])
app.include_router(accreditation_router, prefix="/api/v1/accreditation", tags=["Accreditation"])
app.include_router(geo_router, prefix="/api/v1/geo", tags=["Geo"])
app.include_router(changes_router, prefix="/api/v1/changes", tags=["Changes"])
app.include_router(export_router, prefix="/api/v1/export", tags=["Exports"])
app.include_router(universities_router, prefix="/api/v1/universities", tags=["Universities"])
app.include_router(stats_router, prefix="/api/v1/stats", tags=["Stats"])
app.include_router(health_router, tags=["Health"])


@app.get("/", response_model=RootResponse, summary="API metadata", tags=["Root"])
async def root() -> RootResponse:
    """API root returning service metadata and documentation links."""
    return RootResponse(
        name="African Universities API",
        version="2.0.0",
        docs="/docs",
        redoc="/redoc",
        portal="/portal",
        institutions="/api/v1/institutions",
        universities="/api/v1/universities/",
        stats="/api/v1/stats/",
    )


@app.get(
    "/portal",
    response_class=FileResponse,
    responses={
        200: {"content": {"text/html": {"schema": {"type": "string"}}}},
        404: {"model": ErrorResponse, "description": "Developer portal not found"},
    },
    summary="Developer documentation portal",
    tags=["Root"],
)
async def developer_portal() -> Response:
    """Serve the interactive developer documentation portal."""
    if not PORTAL_PATH.is_file():
        return error_response(message="Developer portal not found.", code=404)
    return FileResponse(PORTAL_PATH, media_type="text/html; charset=utf-8")
