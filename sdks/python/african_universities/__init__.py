from __future__ import annotations

from african_universities.client import AfricanUniversitiesClient, AsyncAfricanUniversitiesClient
from african_universities.exceptions import (
    AfricanUniversitiesError,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from african_universities.models import (
    AccreditationRecord,
    AccreditationStats,
    Campus,
    CountryCoverageStats,
    CountryDetail,
    CountrySummary,
    DomainLookupResult,
    DomainRecord,
    ExportResult,
    Institution,
    InstitutionListPage,
    InstitutionStats,
    NearbyCampusHit,
    PaginationMeta,
    RegulatoryAuthority,
    SourceRecord,
)

__all__ = [
    "AccreditationRecord",
    "AccreditationStats",
    "AfricanUniversitiesClient",
    "AfricanUniversitiesError",
    "AsyncAfricanUniversitiesClient",
    "AuthenticationError",
    "Campus",
    "CountryCoverageStats",
    "CountryDetail",
    "CountrySummary",
    "DomainLookupResult",
    "DomainRecord",
    "ExportResult",
    "Institution",
    "InstitutionListPage",
    "InstitutionStats",
    "NearbyCampusHit",
    "NotFoundError",
    "PaginationMeta",
    "RateLimitError",
    "RegulatoryAuthority",
    "SourceRecord",
    "ValidationError",
]
