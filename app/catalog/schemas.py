from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.catalog.enums import (
    AccreditationStatus,
    CampusType,
    DomainType,
    DomainVerificationStatus,
    EvidenceLevel,
    InstitutionStatus,
    InstitutionType,
    OwnershipType,
    VerificationStatus,
)
from app.catalog.identifiers import normalize_domain
from app.catalog.models import (
    AccreditationRecord,
    Campus,
    Country,
    Domain,
    Institution,
    RegulatoryAuthority,
    Source,
)

DATASET_VERSION = "1.0.0"

INSTITUTION_SORTABLE_FIELDS = frozenset(
    {
        "aua_id",
        "name",
        "abbreviation",
        "institution_type",
        "ownership",
        "established_year",
        "verification_status",
        "created_at",
        "updated_at",
    }
)


def _validate_optional_url(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > 500:
        raise ValueError(f"{label} must be 500 characters or fewer.")
    parsed = urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"{label} must be a valid http or https URL.")
    return cleaned


class ApiMeta(BaseModel):
    api_version: str = "v1"
    dataset_version: str = DATASET_VERSION


class PaginationMeta(ApiMeta):
    count: int
    page: int
    page_size: int
    total_pages: int
    next: str | None = None
    previous: str | None = None


class CountrySummary(BaseModel):
    code: str
    alpha3: str
    name: str
    region: str
    subregion: str

    @classmethod
    def from_model(cls, country: Country) -> CountrySummary:
        return cls(
            code=country.alpha2,
            alpha3=country.alpha3,
            name=country.name,
            region=country.region,
            subregion=country.subregion,
        )


class SourceOut(BaseModel):
    id: str
    source_type: str
    source_name: str
    source_url: str | None = None
    publisher: str
    accessed_at: datetime | None = None
    published_at: datetime | None = None
    license: str | None = None
    notes: str | None = None

    model_config = ConfigDict(from_attributes=True)


class CampusOut(BaseModel):
    id: str
    name: str
    campus_type: str
    address: str | None = None
    city: str
    region: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    is_main_campus: bool
    status: str

    model_config = ConfigDict(from_attributes=True)


class DomainOut(BaseModel):
    id: str
    domain: str
    domain_type: str
    verification_status: str
    is_primary: bool
    last_verified_at: datetime | None = None
    source: SourceOut | None = None

    @classmethod
    def from_model(cls, domain: Domain) -> DomainOut:
        return cls(
            id=domain.id,
            domain=domain.domain,
            domain_type=domain.domain_type,
            verification_status=domain.verification_status,
            is_primary=domain.is_primary,
            last_verified_at=domain.last_verified_at,
            source=SourceOut.model_validate(domain.source) if domain.source else None,
        )


class AuthoritySummary(BaseModel):
    id: str
    name: str
    abbreviation: str | None = None
    website: str | None = None
    authority_type: str

    model_config = ConfigDict(from_attributes=True)


class AccreditationOut(BaseModel):
    id: str
    status: str
    accreditation_type: str | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    last_verified_at: datetime | None = None
    notes: str | None = None
    authority: AuthoritySummary | None = None
    source: SourceOut | None = None

    @classmethod
    def from_model(cls, record: AccreditationRecord) -> AccreditationOut:
        return cls(
            id=record.id,
            status=record.status,
            accreditation_type=record.accreditation_type,
            valid_from=record.valid_from,
            valid_until=record.valid_until,
            last_verified_at=record.last_verified_at,
            notes=record.notes,
            authority=(
                AuthoritySummary.model_validate(record.authority) if record.authority else None
            ),
            source=SourceOut.model_validate(record.source) if record.source else None,
        )


class InstitutionOut(BaseModel):
    id: str
    slug: str
    name: str
    official_name: str
    abbreviation: str | None = None
    country: CountrySummary
    institution_type: str
    ownership: str
    description: str | None = None
    established_year: int | None = None
    status: str
    verification_status: str
    evidence_level: str | None = None
    primary_website: str | None = None
    logo_url: str | None = None
    alternative_names: list[str] = Field(default_factory=list)
    former_names: list[str] = Field(default_factory=list)
    official_languages: list[str] = Field(default_factory=list)
    emails: list[str] = Field(default_factory=list)
    postal_address: str | None = None
    social_urls: list[str] = Field(default_factory=list)
    is_active: bool
    last_verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None
    campuses: list[CampusOut] = Field(default_factory=list)
    domains: list[DomainOut] = Field(default_factory=list)
    accreditation: list[AccreditationOut] = Field(default_factory=list)
    sources: list[SourceOut] = Field(default_factory=list)

    @classmethod
    def from_model(cls, institution: Institution) -> InstitutionOut:
        sources = [
            SourceOut.model_validate(link.source)
            for link in institution.source_links
            if link.source is not None
        ]
        return cls(
            id=institution.aua_id,
            slug=institution.slug,
            name=institution.name,
            official_name=institution.official_name,
            abbreviation=institution.abbreviation,
            country=CountrySummary.from_model(institution.country),
            institution_type=institution.institution_type,
            ownership=institution.ownership,
            description=institution.description,
            established_year=institution.established_year,
            status=institution.status,
            verification_status=institution.verification_status,
            evidence_level=institution.evidence_level,
            primary_website=institution.primary_website,
            logo_url=institution.logo_url,
            alternative_names=list(institution.alternative_names or []),
            former_names=list(institution.former_names or []),
            official_languages=list(institution.official_languages or []),
            emails=list(institution.emails or []),
            postal_address=institution.postal_address,
            social_urls=list(institution.social_urls or []),
            is_active=institution.is_active,
            last_verified_at=institution.last_verified_at,
            created_at=institution.created_at,
            updated_at=institution.updated_at,
            campuses=[CampusOut.model_validate(c) for c in institution.campuses],
            domains=[DomainOut.from_model(d) for d in institution.domains],
            accreditation=[
                AccreditationOut.from_model(a) for a in institution.accreditation_records
            ],
            sources=sources,
        )


class InstitutionDetailResponse(BaseModel):
    status: Literal["success"] = "success"
    data: InstitutionOut
    meta: ApiMeta = Field(default_factory=ApiMeta)


class InstitutionListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[InstitutionOut]
    meta: PaginationMeta


class CampusListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[CampusOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class CampusDetailResponse(BaseModel):
    status: Literal["success"] = "success"
    data: CampusOut
    meta: ApiMeta = Field(default_factory=ApiMeta)


class DomainListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[DomainOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class AccreditationListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[AccreditationOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class SourceListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[SourceOut]
    meta: ApiMeta = Field(default_factory=ApiMeta)


class ResolutionOut(BaseModel):
    query: str
    matched_by: Literal["aua_id", "slug", "external_identifier", "former_name", "merger"]
    institution: InstitutionOut
    merged_into: str | None = None
    merger_notes: str | None = None


class ResolutionResponse(BaseModel):
    status: Literal["success"] = "success"
    data: ResolutionOut
    meta: ApiMeta = Field(default_factory=ApiMeta)


class InstitutionFilters(BaseModel):
    country: str | None = Field(default=None, min_length=2, max_length=2)
    institution_type: InstitutionType | None = None
    ownership: OwnershipType | None = None
    accreditation_status: AccreditationStatus | None = None
    verification_status: VerificationStatus | None = None
    city: str | None = Field(default=None, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    is_active: bool | None = True
    has_verified_domain: bool | None = None
    search: str | None = Field(default=None, max_length=100)
    ordering: str | None = Field(default=None, max_length=40)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("country")
    @classmethod
    def normalize_country(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().upper()

    @field_validator("city", "region", "search")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("ordering")
    @classmethod
    def validate_ordering(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        field_name = cleaned[1:] if cleaned.startswith("-") else cleaned
        if field_name not in INSTITUTION_SORTABLE_FIELDS:
            allowed = ", ".join(sorted(INSTITUTION_SORTABLE_FIELDS))
            raise ValueError(f"Invalid ordering field {cleaned!r}. Allowed: {allowed}")
        return cleaned


class CampusCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    campus_type: CampusType = CampusType.branch
    address: str | None = Field(default=None, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    is_main_campus: bool = False
    status: InstitutionStatus = InstitutionStatus.active


class DomainCreateInput(BaseModel):
    domain: str = Field(..., min_length=3, max_length=253)
    domain_type: DomainType = DomainType.primary
    verification_status: DomainVerificationStatus = DomainVerificationStatus.unverified
    is_primary: bool = False

    @field_validator("domain")
    @classmethod
    def clean_domain(cls, value: str) -> str:
        return normalize_domain(value)


class InstitutionCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    official_name: str | None = Field(default=None, min_length=1, max_length=255)
    abbreviation: str | None = Field(default=None, max_length=30)
    country: str = Field(..., pattern=r"^[A-Za-z]{2}$")
    institution_type: InstitutionType = InstitutionType.university
    ownership: OwnershipType = OwnershipType.unknown
    description: str | None = None
    established_year: int | None = Field(default=None, ge=1800, le=2100)
    status: InstitutionStatus = InstitutionStatus.active
    verification_status: VerificationStatus = VerificationStatus.unverified
    evidence_level: EvidenceLevel | None = None
    primary_website: str | None = Field(default=None, max_length=500)
    logo_url: str | None = Field(default=None, max_length=500)
    alternative_names: list[str] = Field(default_factory=list, max_length=20)
    former_names: list[str] = Field(default_factory=list, max_length=20)
    official_languages: list[str] = Field(default_factory=list, max_length=10)
    emails: list[str] = Field(default_factory=list, max_length=10)
    postal_address: str | None = Field(default=None, max_length=255)
    social_urls: list[str] = Field(default_factory=list, max_length=10)
    campuses: list[CampusCreateRequest] = Field(default_factory=list, max_length=50)
    domains: list[DomainCreateInput] = Field(default_factory=list, max_length=20)

    @field_validator("country")
    @classmethod
    def upper_country(cls, value: str) -> str:
        return value.strip().upper()

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name must not be blank.")
        return cleaned

    @field_validator("primary_website", "logo_url")
    @classmethod
    def check_urls(cls, value: str | None) -> str | None:
        return _validate_optional_url(value, "url")


class InstitutionUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    official_name: str | None = Field(default=None, min_length=1, max_length=255)
    abbreviation: str | None = Field(default=None, max_length=30)
    institution_type: InstitutionType | None = None
    ownership: OwnershipType | None = None
    description: str | None = None
    established_year: int | None = Field(default=None, ge=1800, le=2100)
    status: InstitutionStatus | None = None
    verification_status: VerificationStatus | None = None
    evidence_level: EvidenceLevel | None = None
    primary_website: str | None = Field(default=None, max_length=500)
    logo_url: str | None = Field(default=None, max_length=500)
    alternative_names: list[str] | None = Field(default=None, max_length=20)
    former_names: list[str] | None = Field(default=None, max_length=20)
    is_active: bool | None = None

    @field_validator("primary_website", "logo_url")
    @classmethod
    def check_urls(cls, value: str | None) -> str | None:
        return _validate_optional_url(value, "url")

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> InstitutionUpdateRequest:
        non_nullable = (
            "name",
            "official_name",
            "institution_type",
            "ownership",
            "status",
            "verification_status",
            "is_active",
        )
        for field_name in non_nullable:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} must not be null.")
        return self


# Unused import guard for type-checking convenience
_TYPE_REFS: tuple[Any, ...] = (Campus, RegulatoryAuthority, Source)
