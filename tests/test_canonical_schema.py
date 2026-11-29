from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.catalog import (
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
    ReviewStatus,
    SourceType,
    VerificationStatus,
    format_aua_id,
    next_aua_id,
    normalize_domain,
    normalize_search_text,
    slugify_institution,
    validate_aua_id,
)
from app.catalog.models import (
    AccreditationRecord,
    Campus,
    ChangeLog,
    Country,
    Domain,
    Institution,
    InstitutionIdentifier,
    InstitutionMerger,
    InstitutionSource,
    RegulatoryAuthority,
    Source,
)
from app.database import Base


def test_identifier_slug_and_domain_helpers():
    """Identifier, slug, search normalization, and domain helpers handle valid and invalid inputs."""
    assert format_aua_id("ug", 1) == "AUA-UG-000001"
    assert format_aua_id("KE", 42) == "AUA-KE-000042"
    assert validate_aua_id("aua-ug-000001") == "AUA-UG-000001"

    with pytest.raises(ValueError):
        format_aua_id("UGA", 1)
    with pytest.raises(ValueError):
        format_aua_id("UG", 0)
    with pytest.raises(ValueError):
        validate_aua_id("INVALID-1")

    assert normalize_search_text("  Université de Côte d'Ivoire  ") == "universite de cote d'ivoire"
    assert slugify_institution("São Tomé University", "ST") == "sao-tome-university-st"
    assert slugify_institution("Makerere University") == "makerere-university"

    with pytest.raises(ValueError):
        slugify_institution("!!!")
    with pytest.raises(ValueError):
        slugify_institution("Makerere", "UGA")

    assert normalize_domain("HTTPS://WWW.MAK.AC.UG/admissions?ref=1") == "mak.ac.ug"
    assert normalize_domain("student@Students.MAK.ac.ug") == "students.mak.ac.ug"
    assert normalize_domain("aku.edu.") == "aku.edu"

    for bad in ("", "not a domain", "-bad.ac.ug", "localhost"):
        with pytest.raises(ValueError):
            normalize_domain(bad)


@pytest.mark.asyncio
async def test_canonical_multi_entity_relationships_and_next_aua_id(tmp_path: Path):
    """All 11 canonical tables persist relationships, constraints, mergers, and audit logs."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'canonical.db'}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        uganda = Country(
            name="Uganda",
            official_name="Republic of Uganda",
            alpha2="UG",
            alpha3="UGA",
            numeric_code="800",
            region="Africa",
            subregion="Eastern Africa",
            coverage_status=CoverageStatus.published.value,
        )
        db.add(uganda)
        await db.flush()

        nche = RegulatoryAuthority(
            country_id=uganda.id,
            name="National Council for Higher Education",
            abbreviation="NCHE",
            website="https://unche.or.ug/",
            authority_type=AuthorityType.national_council.value,
        )
        source = Source(
            source_type=SourceType.regulatory_authority.value,
            source_name="NCHE Register of Accredited Institutions",
            source_url="https://unche.or.ug/",
            publisher="National Council for Higher Education",
            accessed_at=datetime.now(UTC),
            license="Public government register",
        )
        db.add_all([nche, source])
        await db.flush()

        first_id = await next_aua_id(db, "UG")
        assert first_id == "AUA-UG-000001"

        makerere = Institution(
            aua_id=first_id,
            legacy_university_id=1,
            slug=slugify_institution("Makerere University", "UG"),
            name="Makerere University",
            official_name="Makerere University",
            name_normalized=normalize_search_text("Makerere University"),
            abbreviation="MAK",
            country_id=uganda.id,
            institution_type=InstitutionType.university.value,
            ownership=OwnershipType.public.value,
            established_year=1922,
            status=InstitutionStatus.active.value,
            verification_status=VerificationStatus.verified.value,
            evidence_level=EvidenceLevel.official_regulator.value,
            primary_website="https://www.mak.ac.ug/",
            alternative_names=["Makerere"],
            former_names=["Makerere College"],
            official_languages=["en"],
            last_verified_at=datetime.now(UTC),
        )
        db.add(makerere)
        await db.flush()

        second_id = await next_aua_id(db, "UG")
        assert second_id == "AUA-UG-000002"

        predecessor = Institution(
            aua_id=second_id,
            slug=slugify_institution("Makerere Technical College", "UG"),
            name="Makerere Technical College",
            official_name="Makerere Technical College",
            name_normalized=normalize_search_text("Makerere Technical College"),
            country_id=uganda.id,
            institution_type=InstitutionType.college_of_higher_education.value,
            ownership=OwnershipType.public.value,
            status=InstitutionStatus.merged.value,
            verification_status=VerificationStatus.partially_verified.value,
            is_active=False,
        )
        db.add(predecessor)
        await db.flush()

        main_campus = Campus(
            institution_id=makerere.id,
            name="Main Campus",
            campus_type=CampusType.main.value,
            city="Kampala",
            city_normalized=normalize_search_text("Kampala"),
            region="Central",
            latitude=0.33375,
            longitude=32.56752,
            is_main_campus=True,
        )
        jinja_campus = Campus(
            institution_id=makerere.id,
            name="Jinja Campus",
            campus_type=CampusType.branch.value,
            city="Jinja",
            city_normalized=normalize_search_text("Jinja"),
            region="Eastern",
            is_main_campus=False,
        )
        primary_domain = Domain(
            institution_id=makerere.id,
            domain="mak.ac.ug",
            domain_type=DomainType.primary.value,
            verification_status=DomainVerificationStatus.verified.value,
            is_primary=True,
            source_id=source.id,
            last_verified_at=datetime.now(UTC),
        )
        accreditation = AccreditationRecord(
            institution_id=makerere.id,
            authority_id=nche.id,
            status=AccreditationStatus.accredited.value,
            accreditation_type="Public University established by Act of Parliament",
            valid_from=date(1970, 7, 1),
            source_id=source.id,
            last_verified_at=datetime.now(UTC),
        )
        source_link = InstitutionSource(
            institution_id=makerere.id,
            source_id=source.id,
            claim_scope="identity_and_accreditation",
        )
        ext_id = InstitutionIdentifier(
            institution_id=makerere.id,
            scheme="nche",
            identifier_value="NCHE-UG-MAK",
            source_id=source.id,
        )
        merger = InstitutionMerger(
            source_institution_id=predecessor.id,
            target_institution_id=makerere.id,
            effective_date=date(1970, 7, 1),
            notes="Historical institutional transition record.",
            source_id=source.id,
        )
        audit = ChangeLog(
            entity_type="institution",
            entity_id=makerere.aua_id,
            institution_id=makerere.id,
            field_name="verification_status",
            previous_value="unverified",
            new_value="verified",
            source_id=source.id,
            actor="seed_migration",
            review_status=ReviewStatus.approved.value,
            is_public=True,
        )
        db.add_all(
            [
                main_campus,
                jinja_campus,
                primary_domain,
                accreditation,
                source_link,
                ext_id,
                merger,
                audit,
            ]
        )
        await db.commit()

        loaded = (
            await db.execute(select(Institution).where(Institution.aua_id == "AUA-UG-000001"))
        ).scalar_one()
        assert loaded.name == "Makerere University"
        assert loaded.legacy_university_id == 1

        # Unique constraint on (institution_id, domain)
        db.add(
            Domain(
                institution_id=makerere.id,
                domain="mak.ac.ug",
                domain_type=DomainType.secondary.value,
            )
        )
        with pytest.raises(IntegrityError):
            await db.commit()
        await db.rollback()

    await engine.dispose()
