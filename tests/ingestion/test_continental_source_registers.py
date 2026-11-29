from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.catalog.enums import CoverageStatus
from app.catalog.models import Country, Institution, RegulatoryAuthority
from app.ingestion.pipeline import sync_all_data_packs_to_db
from app.ingestion.validator import load_source_register, validate_all_data_packs

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_ROOT = PROJECT_ROOT / "data"

PHASE3_WEST = ("NG", "GH", "SN", "CI", "CM", "BJ", "TG", "SL", "LR", "GM")
PHASE4_CENTRAL = ("CD", "CG", "GA", "TD", "CF", "GQ", "AO")
PHASE5_SOUTHERN = ("ZA", "ZM", "ZW", "BW", "NA", "MW", "MZ", "LS", "SZ")
PHASE6_NORTH = ("EG", "MA", "DZ", "TN", "LY", "SD", "MR")
PHASE3_TO_6 = (*PHASE3_WEST, *PHASE4_CENTRAL, *PHASE5_SOUTHERN, *PHASE6_NORTH)


def test_phase3_to_6_registers_exist_and_have_zero_placeholder_packs():
    """All 33 Phase 3 to 6 priority countries have validated source_mapped registers and no placeholder packs."""
    report = validate_all_data_packs(DATA_ROOT)
    assert report.ok, f"Validation failed: {report.errors}"
    assert report.countries_count == 54
    assert report.registers_validated == 40
    assert report.packs_validated == 7

    for code in PHASE3_TO_6:
        reg_path = DATA_ROOT / "sources" / "countries" / f"{code}.json"
        assert reg_path.is_file(), f"Missing regulatory source register for {code}"
        reg = load_source_register(reg_path)
        assert reg.country == code
        assert reg.coverage_status == CoverageStatus.source_mapped
        assert len(reg.authorities) >= 1
        assert len(reg.sources) >= 1
        assert len(reg.limitations) >= 1

        pack_dir = DATA_ROOT / "countries" / code
        assert not pack_dir.exists(), f"Unexpected placeholder pack directory for {code}"


@pytest.mark.asyncio
async def test_coverage_endpoints_distinguish_all_four_states_without_placeholders(
    client, db_session
):
    """Ingesting all registers and packs exposes published, partial, source_mapped, and not_started accurately."""
    await sync_all_data_packs_to_db(db_session, DATA_ROOT)

    placeholder_count = (
        await db_session.execute(
            select(func.count(Institution.id))
            .join(Country, Institution.country_id == Country.id)
            .where(
                Country.coverage_status.in_(
                    [CoverageStatus.source_mapped.value, CoverageStatus.not_started.value]
                )
            )
        )
    ).scalar_one()
    assert placeholder_count == 0

    ng_country = (
        await db_session.execute(select(Country).where(Country.alpha2 == "NG"))
    ).scalar_one()
    assert ng_country.coverage_status == CoverageStatus.source_mapped.value
    ng_authorities = (
        (
            await db_session.execute(
                select(RegulatoryAuthority).where(RegulatoryAuthority.country_id == ng_country.id)
            )
        )
        .scalars()
        .all()
    )
    assert any(a.abbreviation == "NUC" for a in ng_authorities)

    stats_res = await client.get("/api/v1/stats/countries")
    assert stats_res.status_code == 200
    stats = stats_res.json()["data"]
    assert stats["countries_in_scope"] == 54
    assert stats["countries_with_published_data"] == 7
    assert stats["by_coverage_status"] == {
        "published": 1,
        "partial": 6,
        "source_mapped": 33,
        "not_started": 14,
    }

    mapped_res = await client.get("/api/v1/countries?coverage_status=source_mapped")
    assert mapped_res.status_code == 200
    mapped_countries = mapped_res.json()["data"]
    assert len(mapped_countries) == 33
    assert all(c["institution_count"] == 0 for c in mapped_countries)

    ng_res = await client.get("/api/v1/countries/NG")
    assert ng_res.status_code == 200
    ng_data = ng_res.json()["data"]
    assert ng_data["coverage_status"] == "source_mapped"
    assert ng_data["institution_count"] == 0
    assert any(a["abbreviation"] == "NUC" for a in ng_data["authorities"])
