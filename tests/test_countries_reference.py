from __future__ import annotations

import json
import re
from pathlib import Path

from pydantic import BaseModel, Field, field_validator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COUNTRIES_PATH = PROJECT_ROOT / "data" / "countries.json"
VALID_SUBREGIONS = frozenset(
    {
        "Eastern Africa",
        "Middle Africa",
        "Northern Africa",
        "Southern Africa",
        "Western Africa",
    }
)


class CountryReference(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    official_name: str = Field(..., min_length=2, max_length=150)
    alpha2: str = Field(..., pattern=r"^[A-Z]{2}$")
    alpha3: str = Field(..., pattern=r"^[A-Z]{3}$")
    numeric_code: str = Field(..., pattern=r"^[0-9]{3}$")
    region: str = Field(..., pattern=r"^Africa$")
    subregion: str

    @field_validator("subregion")
    @classmethod
    def validate_subregion(cls, value: str) -> str:
        if value not in VALID_SUBREGIONS:
            raise ValueError(f"Unsupported UN M49 African subregion: {value!r}")
        return value


def test_african_countries_reference_dataset_is_complete_and_unique():
    """data/countries.json contains all 54 African UN member states with unique ISO 3166-1 codes."""
    raw = json.loads(COUNTRIES_PATH.read_text(encoding="utf-8"))
    assert len(raw) == 54

    records = [CountryReference.model_validate(item) for item in raw]
    assert len({r.name for r in records}) == 54
    assert len({r.official_name for r in records}) == 54
    assert len({r.alpha2 for r in records}) == 54
    assert len({r.alpha3 for r in records}) == 54
    assert len({r.numeric_code for r in records}) == 54

    # Verify key phase countries and exact ISO mappings
    by_alpha2 = {r.alpha2: r for r in records}
    assert by_alpha2["UG"].alpha3 == "UGA" and by_alpha2["UG"].numeric_code == "800"
    assert by_alpha2["KE"].alpha3 == "KEN" and by_alpha2["KE"].numeric_code == "404"
    assert by_alpha2["TZ"].alpha3 == "TZA" and by_alpha2["TZ"].numeric_code == "834"
    assert by_alpha2["RW"].alpha3 == "RWA" and by_alpha2["RW"].numeric_code == "646"
    assert by_alpha2["NG"].alpha3 == "NGA" and by_alpha2["NG"].numeric_code == "566"
    assert by_alpha2["GH"].alpha3 == "GHA" and by_alpha2["GH"].numeric_code == "288"
    assert by_alpha2["ZA"].alpha3 == "ZAF" and by_alpha2["ZA"].numeric_code == "710"
    assert by_alpha2["EG"].alpha3 == "EGY" and by_alpha2["EG"].numeric_code == "818"
    assert by_alpha2["CD"].alpha3 == "COD" and by_alpha2["CD"].numeric_code == "180"
    assert by_alpha2["CG"].alpha3 == "COG" and by_alpha2["CG"].numeric_code == "178"
    assert by_alpha2["CI"].alpha3 == "CIV" and by_alpha2["CI"].numeric_code == "384"

    # Verify all five subregions are represented
    assert {r.subregion for r in records} == VALID_SUBREGIONS


def test_governance_and_contribution_templates_exist():
    """Governance policies and GitHub issue/PR templates exist and are non-empty."""
    expected = (
        PROJECT_ROOT / "GOVERNANCE.md",
        PROJECT_ROOT / "CODE_OF_CONDUCT.md",
        PROJECT_ROOT / "DATA_POLICY.md",
        PROJECT_ROOT / ".github" / "pull_request_template.md",
        PROJECT_ROOT / ".github" / "ISSUE_TEMPLATE" / "institution-submission.yml",
        PROJECT_ROOT / ".github" / "ISSUE_TEMPLATE" / "data-correction.yml",
        PROJECT_ROOT / ".github" / "ISSUE_TEMPLATE" / "country-data-pack.yml",
    )
    for path in expected:
        assert path.is_file(), f"Missing expected governance file: {path}"
        content = path.read_text(encoding="utf-8")
        assert len(content.strip()) > 100
        if path.suffix == ".yml":
            assert re.search(r"^name:\s+\S+", content, flags=re.MULTILINE)
