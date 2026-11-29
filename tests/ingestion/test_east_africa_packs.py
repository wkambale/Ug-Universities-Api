from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.catalog.enums import AccreditationStatus, CoverageStatus, VerificationStatus
from app.catalog.models import AccreditationRecord, Country, Institution, RegulatoryAuthority
from app.database import Base
from app.ingestion.pipeline import sync_all_data_packs_to_db
from app.ingestion.validator import load_country_pack, load_source_register, validate_all_data_packs

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_ROOT = PROJECT_ROOT / "data"
EAST_AFRICA_PHASE2 = ("KE", "TZ", "RW", "BI", "SS", "ET")


def test_phase2_east_africa_registers_and_packs_exist_and_validate():
    """All 6 Phase 2 East Africa countries have source registers, starter packs, and READMEs."""
    report = validate_all_data_packs(DATA_ROOT)
    assert report.ok, f"Validation failed: {report.errors}"
    assert report.registers_validated >= 7
    assert report.packs_validated >= 7
    assert report.institutions_validated >= 73  # 47 UG + 26 Phase 2 East Africa

    for code in EAST_AFRICA_PHASE2:
        reg_path = DATA_ROOT / "sources" / "countries" / f"{code}.json"
        pack_dir = DATA_ROOT / "countries" / code
        assert reg_path.is_file(), f"Missing source register for {code}"
        assert (pack_dir / "README.md").is_file(), f"Missing README.md for {code}"

        reg = load_source_register(reg_path)
        pack = load_country_pack(pack_dir)
        assert reg.country == code
        assert len(reg.authorities) >= 1
        assert len(reg.limitations) >= 1
        assert pack.metadata.country == code
        assert pack.metadata.coverage_status == CoverageStatus.partial
        assert len(pack.institutions) >= 3

        readme = (pack_dir / "README.md").read_text(encoding="utf-8")
        assert "Known data limitations" in readme
        assert "Regulatory authorities" in readme

        authority_keys = {a.authority_key for a in reg.authorities}
        for inst in pack.institutions:
            assert inst.verification_status == VerificationStatus.partially_verified
            assert len(inst.source_keys) >= 1
            for acc in inst.accreditation:
                assert acc.status == AccreditationStatus.not_verified
                assert acc.authority_key in authority_keys


@pytest.mark.asyncio
async def test_phase2_east_africa_packs_ingest_with_authorities_and_partial_status(
    tmp_path: Path,
):
    """Ingesting repository packs links East African institutions to national authorities."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'ea.db'}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        report = await sync_all_data_packs_to_db(db, DATA_ROOT)
        assert report.institutions_inserted >= 73
        assert report.authorities_synced >= 14

        for code in EAST_AFRICA_PHASE2:
            country = (await db.execute(select(Country).where(Country.alpha2 == code))).scalar_one()
            assert country.coverage_status == CoverageStatus.partial.value

            inst_count = (
                await db.execute(
                    select(func.count(Institution.id)).where(Institution.country_id == country.id)
                )
            ).scalar_one()
            assert inst_count >= 3

            auth_count = (
                await db.execute(
                    select(func.count(RegulatoryAuthority.id)).where(
                        RegulatoryAuthority.country_id == country.id
                    )
                )
            ).scalar_one()
            assert auth_count >= 1

            linked_acc = (
                await db.execute(
                    select(func.count(AccreditationRecord.id))
                    .join(Institution, AccreditationRecord.institution_id == Institution.id)
                    .where(
                        Institution.country_id == country.id,
                        AccreditationRecord.authority_id.is_not(None),
                    )
                )
            ).scalar_one()
            assert linked_acc == inst_count

    await engine.dispose()
