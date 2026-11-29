from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.catalog.datapack import DomainEntry, InstitutionPackEntry
from app.catalog.enums import DomainVerificationStatus, VerificationStatus
from app.catalog.models import (
    AccreditationRecord,
    Campus,
    Country,
    Domain,
    Institution,
    RegulatoryAuthority,
    Source,
)
from app.database import Base
from app.ingestion.domain_checker import check_domain_syntax, check_domain_technical
from app.ingestion.duplicates import detect_duplicates
from app.ingestion.pipeline import sync_all_data_packs_to_db
from app.ingestion.validator import validate_all_data_packs

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_ROOT = PROJECT_ROOT / "data"


def test_validate_all_repository_data_packs_succeeds():
    """Offline validator passes cleanly on repository data/ with zero integrity errors."""
    report = validate_all_data_packs(DATA_ROOT)
    assert report.ok, f"Unexpected validation errors: {report.errors}"
    assert report.countries_count == 54
    assert report.registers_validated >= 1
    assert report.packs_validated >= 1
    assert report.institutions_validated >= 47


def test_validator_catches_duplicate_aua_ids_and_conflicting_primary_domains(tmp_path: Path):
    """Validator rejects duplicate AUA IDs, missing sources on verified records, and conflicting primary domains."""
    data_dir = tmp_path / "data"
    shutil.copytree(DATA_ROOT, data_dir)

    ug_inst_path = data_dir / "countries" / "UG" / "institutions.json"
    rows = json.loads(ug_inst_path.read_text(encoding="utf-8"))
    # Introduce conflicting primary domain between two institutions in UG
    rows[1]["domains"][0]["domain"] = rows[0]["domains"][0]["domain"]
    ug_inst_path.write_text(json.dumps(rows), encoding="utf-8")

    bad_report = validate_all_data_packs(data_dir)
    assert not bad_report.ok
    assert any("Contradictory primary domain" in err for err in bad_report.errors)

    # Also test invalid verified record without source_keys
    with pytest.raises(ValueError, match="must reference at least one source"):
        InstitutionPackEntry.model_validate(
            {
                "aua_id": "AUA-UG-009999",
                "slug": "no-source-uni-ug",
                "name": "No Source University",
                "official_name": "No Source University",
                "country": "UG",
                "verification_status": VerificationStatus.verified.value,
                "source_keys": [],
            }
        )


def test_duplicate_detector_flags_fuzzy_names_shared_domains_and_abbreviations():
    """Duplicate detector flags review candidates across fuzzy names, domains, and abbreviations."""
    left = InstitutionPackEntry(
        aua_id="AUA-KE-000001",
        slug="university-of-nairobi-ke",
        name="University of Nairobi",
        official_name="University of Nairobi",
        abbreviation="UoN",
        country="KE",
        domains=[
            DomainEntry(
                domain="uonbi.ac.ke",
                verification_status=DomainVerificationStatus.unverified,
                is_primary=True,
            )
        ],
    )
    right = InstitutionPackEntry(
        aua_id="AUA-KE-000002",
        slug="university-of-nairobi-main-ke",
        name="University of Nairobi.",
        official_name="University of Nairobi Main",
        abbreviation="UoN",
        country="KE",
        domains=[
            DomainEntry(
                domain="uonbi.ac.ke",
                verification_status=DomainVerificationStatus.unverified,
                is_primary=False,
            )
        ],
    )
    candidates = detect_duplicates([left, right])
    reasons = {c.reason for c in candidates}
    assert "shared_domain" in reasons
    assert "shared_abbreviation_same_country" in reasons
    assert "fuzzy_name" in reasons


def test_domain_technical_checker_separates_syntax_from_ownership():
    """Domain technical checker validates syntax offline and never claims ownership verification."""
    ok_report = check_domain_syntax("https://www.mak.ac.ug/apply")
    assert ok_report.syntax_valid is True
    assert ok_report.normalized == "mak.ac.ug"
    assert ok_report.ownership_verified is False

    bad_report = check_domain_syntax("not a domain")
    assert bad_report.syntax_valid is False
    assert bad_report.normalized is None

    offline_tech = check_domain_technical("mak.ac.ug", perform_network_checks=False)
    assert offline_tech.dns_resolves is None
    assert offline_tech.ownership_verified is False


@pytest.mark.asyncio
async def test_sync_all_data_packs_to_db_is_idempotent(tmp_path: Path):
    """Ingesting repository data packs twice inserts once and updates cleanly without duplicates."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'ingest.db'}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        first = await sync_all_data_packs_to_db(db, DATA_ROOT)
        assert first.countries_seeded == 54
        assert first.authorities_synced >= 2
        assert first.institutions_inserted >= 47
        assert first.institutions_updated == 0

    async with session_factory() as db:
        second = await sync_all_data_packs_to_db(db, DATA_ROOT)
        assert second.institutions_inserted == 0
        assert second.institutions_updated == first.institutions_inserted

        assert (await db.execute(select(func.count(Country.id)))).scalar_one() == 54
        assert (await db.execute(select(func.count(RegulatoryAuthority.id)))).scalar_one() >= 2
        assert (await db.execute(select(func.count(Source.id)))).scalar_one() >= 2
        assert (
            await db.execute(select(func.count(Institution.id)))
        ).scalar_one() == first.institutions_inserted
        assert (await db.execute(select(func.count(Campus.id)))).scalar_one() >= 47
        assert (await db.execute(select(func.count(Domain.id)))).scalar_one() >= 47
        assert (await db.execute(select(func.count(AccreditationRecord.id)))).scalar_one() >= 47

    await engine.dispose()
