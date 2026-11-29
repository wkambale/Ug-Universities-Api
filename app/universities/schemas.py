from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class UniversityType(StrEnum):
    public = "public"
    private = "private"
    military = "military"


class UniversityBase(BaseModel):
    name: str
    abbrev: str | None = None
    location: str
    type: UniversityType
    domains: list[str] = []
    web_pages: list[str] = []
    latitude: float | None = None
    longitude: float | None = None
    established: int | None = None
    logo_url: str | None = None


class UniversityCreate(UniversityBase):
    pass


class UniversityUpdate(BaseModel):
    name: str | None = None
    abbrev: str | None = None
    location: str | None = None
    type: UniversityType | None = None
    domains: list[str] | None = None
    web_pages: list[str] | None = None
    latitude: float | None = None
    longitude: float | None = None
    established: int | None = None
    logo_url: str | None = None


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
