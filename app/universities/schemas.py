from __future__ import annotations

import re
from datetime import datetime
from enum import StrEnum
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_DOMAIN_PATTERN = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
)
_CONTROL_OR_SPACE = re.compile(r"[\s\x00-\x1f\x7f]")
_NON_NULLABLE_UPDATE_FIELDS = frozenset(
    {"name", "location", "type", "domains", "web_pages", "is_active"}
)


def _clean_required_text(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} must not be blank.")
    return cleaned


def _clean_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_domain_list(values: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in values:
        domain = raw.strip().lower().rstrip(".")
        if not domain or not _DOMAIN_PATTERN.match(domain):
            raise ValueError(f"Invalid domain name: {raw!r}")
        if domain not in seen:
            seen.add(domain)
            normalized.append(domain)
    return normalized


def _validate_http_url(value: str, field_label: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_label} must not be blank.")
    if len(cleaned) > 500:
        raise ValueError(f"{field_label} must be 500 characters or fewer.")
    if _CONTROL_OR_SPACE.search(cleaned):
        raise ValueError(f"{field_label} must not contain whitespace or control characters.")
    parsed = urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"{field_label} must be a valid http or https URL: {value!r}")
    return cleaned


def _validate_web_pages(values: list[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in values:
        url = _validate_http_url(raw, "web_pages entry")
        if url not in seen:
            seen.add(url)
            normalized.append(url)
    return normalized


class UniversityType(StrEnum):
    public = "public"
    private = "private"
    military = "military"


class UniversityBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    abbrev: str | None = Field(default=None, max_length=20)
    location: str = Field(..., min_length=1, max_length=100)
    type: UniversityType
    domains: list[str] = Field(default_factory=list, max_length=20)
    web_pages: list[str] = Field(default_factory=list, max_length=20)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    established: int | None = Field(default=None, ge=1800, le=2100)
    logo_url: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _clean_required_text(value, "name")

    @field_validator("location")
    @classmethod
    def validate_location(cls, value: str) -> str:
        return _clean_required_text(value, "location")

    @field_validator("abbrev")
    @classmethod
    def validate_abbrev(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)

    @field_validator("domains")
    @classmethod
    def validate_domains(cls, value: list[str]) -> list[str]:
        return _validate_domain_list(value)

    @field_validator("web_pages")
    @classmethod
    def validate_web_pages(cls, value: list[str]) -> list[str]:
        return _validate_web_pages(value)

    @field_validator("logo_url")
    @classmethod
    def validate_logo_url(cls, value: str | None) -> str | None:
        cleaned = _clean_optional_text(value)
        if cleaned is None:
            return None
        return _validate_http_url(cleaned, "logo_url")


class UniversityCreate(UniversityBase):
    pass


class UniversityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    abbrev: str | None = Field(default=None, max_length=20)
    location: str | None = Field(default=None, min_length=1, max_length=100)
    type: UniversityType | None = None
    domains: list[str] | None = Field(default=None, max_length=20)
    web_pages: list[str] | None = Field(default=None, max_length=20)
    latitude: float | None = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    established: int | None = Field(default=None, ge=1800, le=2100)
    logo_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "name")

    @field_validator("location")
    @classmethod
    def validate_location(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_required_text(value, "location")

    @field_validator("abbrev")
    @classmethod
    def validate_abbrev(cls, value: str | None) -> str | None:
        return _clean_optional_text(value)

    @field_validator("domains")
    @classmethod
    def validate_domains(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _validate_domain_list(value)

    @field_validator("web_pages")
    @classmethod
    def validate_web_pages(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _validate_web_pages(value)

    @field_validator("logo_url")
    @classmethod
    def validate_logo_url(cls, value: str | None) -> str | None:
        cleaned = _clean_optional_text(value)
        if cleaned is None:
            return None
        return _validate_http_url(cleaned, "logo_url")

    @model_validator(mode="after")
    def reject_explicit_nulls_for_required_fields(self) -> UniversityUpdate:
        for field_name in _NON_NULLABLE_UPDATE_FIELDS:
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"{field_name} must not be null.")
        return self


class UniversityOut(UniversityBase):
    id: int
    alpha_two_code: str
    alpha_three_code: str
    country: str
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class UniversityGeo(BaseModel):
    id: int
    name: str
    abbrev: str | None = None
    location: str
    type: UniversityType
    latitude: float | None = None
    longitude: float | None = None

    model_config = ConfigDict(from_attributes=True)


class UniversityResponse(BaseModel):
    status: Literal["success"] = "success"
    data: UniversityOut


class UniversityDataListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[UniversityOut]


class UniversityListResponse(BaseModel):
    status: Literal["success"] = "success"
    count: int
    page: int
    page_size: int
    total_pages: int
    next: str | None
    previous: str | None
    results: list[UniversityOut]


class UniversityGeoListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[UniversityGeo]
