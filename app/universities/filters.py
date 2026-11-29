from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.universities.schemas import UniversityType

SORTABLE_FIELDS = frozenset(
    {
        "id",
        "name",
        "abbrev",
        "location",
        "type",
        "established",
        "created_at",
        "updated_at",
    }
)


class UniversityFilters(BaseModel):
    type: UniversityType | None = None
    location: str | None = Field(default=None, max_length=100)
    search: str | None = Field(default=None, max_length=100)
    is_active: bool | None = True
    ordering: str | None = Field(default=None, max_length=32)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("location", "search")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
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
        if field_name not in SORTABLE_FIELDS:
            allowed = ", ".join(sorted(SORTABLE_FIELDS))
            raise ValueError(f"Invalid ordering field {cleaned!r}. Allowed fields: {allowed}")
        return cleaned
