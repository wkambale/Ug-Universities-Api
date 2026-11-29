from __future__ import annotations

from datetime import date, datetime
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.catalog.enums import (
    AccreditationStatus,
    AuthorityType,
    CampusType,
    CoverageStatus,
    DomainType,
    DomainVerificationStatus,
    EvidenceLevel,
    InstitutionStatus,
    InstitutionType,
    OwnershipType,
    SourceType,
    VerificationStatus,
)
from app.catalog.identifiers import normalize_domain, validate_aua_id


def _validate_optional_http_url(value: str | None, field_name: str) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    parsed = urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"{field_name} must be a valid http or https URL: {value!r}")
    return cleaned


class SourceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_key: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9_]+$")
    source_type: SourceType
    source_name: str = Field(..., min_length=2, max_length=255)
    source_url: str | None = Field(default=None, max_length=500)
    publisher: str = Field(..., min_length=2, max_length=255)
    accessed_at: datetime | None = None
    published_at: datetime | None = None
    license: str | None = Field(default=None, max_length=120)
    notes: str | None = None

    @field_validator("source_url")
    @classmethod
    def check_url(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "source_url")


class AuthorityRegisterEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authority_key: str = Field(..., min_length=2, max_length=80, pattern=r"^[a-z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=255)
    abbreviation: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=500)
    authority_type: AuthorityType

    @field_validator("website")
    @classmethod
    def check_website(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "website")


class CountrySourceRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country: str = Field(..., pattern=r"^[A-Z]{2}$")
    country_name: str = Field(..., min_length=2, max_length=100)
    coverage_status: CoverageStatus
    last_reviewed: date
    authorities: list[AuthorityRegisterEntry] = Field(default_factory=list)
    sources: list[SourceEntry] = Field(default_factory=list)
    collection_methodology: str = Field(..., min_length=10)
    limitations: list[str] = Field(default_factory=list)


class CampusEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=255)
    campus_type: CampusType = CampusType.main
    address: str | None = Field(default=None, max_length=255)
    city: str = Field(..., min_length=1, max_length=100)
    region: str | None = Field(default=None, max_length=100)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    is_main_campus: bool = False
    status: InstitutionStatus = InstitutionStatus.active


class DomainEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(..., min_length=3, max_length=253)
    domain_type: DomainType = DomainType.primary
    verification_status: DomainVerificationStatus = DomainVerificationStatus.unverified
    is_primary: bool = False
    source_key: str | None = Field(default=None, max_length=80)
    last_verified_at: datetime | None = None

    @field_validator("domain")
    @classmethod
    def check_domain(cls, value: str) -> str:
        return normalize_domain(value)


class AccreditationEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    authority_key: str | None = Field(default=None, max_length=80)
    status: AccreditationStatus = AccreditationStatus.not_verified
    accreditation_type: str | None = Field(default=None, max_length=120)
    valid_from: date | None = None
    valid_until: date | None = None
    source_key: str | None = Field(default=None, max_length=80)
    last_verified_at: datetime | None = None
    notes: str | None = None


class InstitutionPackEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    aua_id: str
    slug: str = Field(..., min_length=2, max_length=255, pattern=r"^[a-z0-9-]+$")
    name: str = Field(..., min_length=1, max_length=255)
    official_name: str = Field(..., min_length=1, max_length=255)
    abbreviation: str | None = Field(default=None, max_length=30)
    country: str = Field(..., pattern=r"^[A-Z]{2}$")
    institution_type: InstitutionType = InstitutionType.university
    ownership: OwnershipType = OwnershipType.unknown
    description: str | None = None
    established_year: int | None = Field(default=None, ge=1800, le=2100)
    status: InstitutionStatus = InstitutionStatus.active
    verification_status: VerificationStatus = VerificationStatus.unverified
    evidence_level: EvidenceLevel | None = None
    primary_website: str | None = Field(default=None, max_length=500)
    logo_url: str | None = Field(default=None, max_length=500)
    alternative_names: list[str] = Field(default_factory=list)
    former_names: list[str] = Field(default_factory=list)
    official_languages: list[str] = Field(default_factory=list)
    emails: list[str] = Field(default_factory=list)
    postal_address: str | None = Field(default=None, max_length=255)
    social_urls: list[str] = Field(default_factory=list)
    campuses: list[CampusEntry] = Field(default_factory=list)
    domains: list[DomainEntry] = Field(default_factory=list)
    accreditation: list[AccreditationEntry] = Field(default_factory=list)
    source_keys: list[str] = Field(default_factory=list)

    @field_validator("aua_id")
    @classmethod
    def check_aua_id(cls, value: str) -> str:
        return validate_aua_id(value)

    @field_validator("primary_website", "logo_url")
    @classmethod
    def check_urls(cls, value: str | None) -> str | None:
        return _validate_optional_http_url(value, "url")

    @model_validator(mode="after")
    def validate_consistency(self) -> InstitutionPackEntry:
        if not self.aua_id.startswith(f"AUA-{self.country}-"):
            raise ValueError(f"aua_id {self.aua_id!r} must match country {self.country!r}")
        primary_domains = [d for d in self.domains if d.is_primary]
        if len(primary_domains) > 1:
            raise ValueError(f"Institution {self.aua_id} has multiple primary domains")
        if self.verification_status == VerificationStatus.verified and not self.source_keys:
            raise ValueError(
                f"Verified institution {self.aua_id} must reference at least one source"
            )
        return self


class CountryPackMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    country: str = Field(..., pattern=r"^[A-Z]{2}$")
    dataset_version: str = Field(..., pattern=r"^[0-9]+\.[0-9]+\.[0-9]+$")
    last_updated: date
    coverage_status: CoverageStatus
    institution_count: int = Field(..., ge=0)
    license: str = Field(..., min_length=2, max_length=120)
    notes: str | None = None


class CountryDataPack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metadata: CountryPackMetadata
    sources: list[SourceEntry]
    institutions: list[InstitutionPackEntry]

    @model_validator(mode="after")
    def validate_pack_integrity(self) -> CountryDataPack:
        source_keys = {s.source_key for s in self.sources}
        if len(source_keys) != len(self.sources):
            raise ValueError("Duplicate source_key found in sources.json")
        if self.metadata.institution_count != len(self.institutions):
            raise ValueError(
                f"metadata.institution_count ({self.metadata.institution_count}) "
                f"does not match institutions count ({len(self.institutions)})"
            )

        seen_aua: set[str] = set()
        seen_slugs: set[str] = set()
        for inst in self.institutions:
            if inst.country != self.metadata.country:
                raise ValueError(
                    f"Institution {inst.aua_id} country {inst.country!r} "
                    f"does not match pack country {self.metadata.country!r}"
                )
            if inst.aua_id in seen_aua:
                raise ValueError(f"Duplicate aua_id in country pack: {inst.aua_id}")
            seen_aua.add(inst.aua_id)
            if inst.slug in seen_slugs:
                raise ValueError(f"Duplicate slug in country pack: {inst.slug}")
            seen_slugs.add(inst.slug)

            for key in inst.source_keys:
                if key not in source_keys:
                    raise ValueError(
                        f"Institution {inst.aua_id} references unknown source_key {key!r}"
                    )
            for dom in inst.domains:
                if dom.source_key and dom.source_key not in source_keys:
                    raise ValueError(
                        f"Domain {dom.domain} references unknown source_key {dom.source_key!r}"
                    )
            for acc in inst.accreditation:
                if acc.source_key and acc.source_key not in source_keys:
                    raise ValueError(
                        f"Accreditation on {inst.aua_id} references unknown source_key {acc.source_key!r}"
                    )
        return self
