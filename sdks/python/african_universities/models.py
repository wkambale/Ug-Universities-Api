from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CountrySummary(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str
    name: str
    subregion: str | None = None


class RegulatoryAuthority(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int | None = None
    name: str
    abbreviation: str | None = None
    website: str | None = None
    authority_type: str | None = None


class CountryDetail(BaseModel):
    model_config = ConfigDict(extra="ignore")

    code: str
    alpha3: str
    numeric_code: str
    name: str
    official_name: str
    region: str
    subregion: str
    coverage_status: str
    institution_count: int = 0
    verified_institution_count: int = 0
    authorities: list[RegulatoryAuthority] = Field(default_factory=list)


class Campus(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: int | None = None
    name: str
    campus_type: str = "main"
    address: str | None = None
    city: str
    region: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    is_main_campus: bool = False
    status: str = "active"


class DomainRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    domain: str
    domain_type: str = "primary"
    verification_status: str = "unverified"
    is_primary: bool = False
    last_verified_at: datetime | None = None


class AccreditationRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    status: str
    accreditation_type: str | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    authority: RegulatoryAuthority | None = None
    notes: str | None = None


class SourceRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_type: str
    source_name: str
    source_url: str | None = None
    publisher: str
    accessed_at: datetime | None = None
    license: str | None = None


class Institution(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    slug: str
    name: str
    official_name: str | None = None
    abbreviation: str | None = None
    country: CountrySummary
    institution_type: str
    ownership: str
    status: str = "active"
    verification_status: str = "unverified"
    primary_website: str | None = None
    established_year: int | None = None
    campuses: list[Campus] = Field(default_factory=list)
    domains: list[DomainRecord] = Field(default_factory=list)
    accreditation: list[AccreditationRecord] = Field(default_factory=list)
    sources: list[SourceRecord] = Field(default_factory=list)


class PaginationMeta(BaseModel):
    model_config = ConfigDict(extra="ignore")

    page: int
    page_size: int
    total: int
    total_pages: int
    next: str | None = None
    previous: str | None = None


class InstitutionListPage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    data: list[Institution] = Field(default_factory=list)
    pagination: PaginationMeta | None = None


class DomainLookupResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    query_domain: str
    matched: bool
    match_type: str
    matched_domain: str | None = None
    domain_type: str | None = None
    verification_status: str | None = None
    institution: Institution | None = None
    evidence: list[SourceRecord] = Field(default_factory=list)
    disclaimer: str = ""


class NearbyCampusHit(BaseModel):
    model_config = ConfigDict(extra="ignore")

    institution_id: str
    institution_name: str
    campus_name: str
    city: str
    country: str
    latitude: float
    longitude: float
    distance_km: float


class CountryCoverageStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    countries_in_scope: int
    countries_with_published_data: int
    by_coverage_status: dict[str, int] = Field(default_factory=dict)
    by_subregion: dict[str, int] = Field(default_factory=dict)


class InstitutionStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total_institutions: int
    active_institutions: int
    by_institution_type: dict[str, int] = Field(default_factory=dict)
    by_ownership: dict[str, int] = Field(default_factory=dict)
    by_verification_status: dict[str, int] = Field(default_factory=dict)
    verified_domains: int = 0
    total_campuses: int = 0
    records_awaiting_review: int = 0
    last_updated: datetime | None = None


class AccreditationStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    total_records: int
    authorities_count: int
    by_status: dict[str, int] = Field(default_factory=dict)
    records_with_validity_dates: int = 0
    records_without_validity_dates: int = 0


class ExportResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: bytes
    content_type: str
    dataset_version: str | None = None
    generated_at: str | None = None
    attribution: str | None = None
    parsed_json: dict[str, Any] | None = None
