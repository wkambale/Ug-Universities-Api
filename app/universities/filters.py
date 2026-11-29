from pydantic import BaseModel, Field

from app.universities.schemas import UniversityType


class UniversityFilters(BaseModel):
    type: UniversityType | None = None
    location: str | None = None
    search: str | None = None
    is_active: bool | None = True
    ordering: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
