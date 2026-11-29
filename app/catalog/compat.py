from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.enums import (
    CampusType,
    CoverageStatus,
    DomainType,
    DomainVerificationStatus,
    InstitutionStatus,
    InstitutionType,
    OwnershipType,
    ReviewStatus,
    VerificationStatus,
)
from app.catalog.identifiers import (
    next_aua_id,
    normalize_domain,
    normalize_search_text,
    slugify_institution,
)
from app.catalog.models import Campus, ChangeLog, Country, Domain, Institution
from app.universities.models import University

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
COUNTRIES_REFERENCE_PATH = PROJECT_ROOT / "data" / "countries.json"

_LEGACY_TYPE_TO_OWNERSHIP: dict[str, str] = {
    "public": OwnershipType.public.value,
    "private": OwnershipType.private.value,
    "military": OwnershipType.military.value,
}


@lru_cache(maxsize=1)
def load_country_reference_map() -> dict[str, dict[str, Any]]:
    """Load the 54-country African ISO 3166-1 reference map keyed by alpha-2 code."""
    entries: list[dict[str, Any]] = json.loads(COUNTRIES_REFERENCE_PATH.read_text(encoding="utf-8"))
    return {entry["alpha2"].upper(): entry for entry in entries}


async def ensure_country(db: AsyncSession, alpha2: str) -> Country:
    """Return the persisted Country row for alpha2, inserting it from reference data if absent."""
    code = (alpha2 or "UG").strip().upper()
    existing = (
        await db.execute(select(Country).where(Country.alpha2 == code))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    ref = load_country_reference_map().get(code)
    if ref is None:
        ref = {
            "name": code,
            "official_name": code,
            "alpha2": code,
            "alpha3": f"{code}X"[:3],
            "numeric_code": "999",
            "region": "Africa",
            "subregion": "Eastern Africa",
        }

    country = Country(
        name=ref["name"],
        official_name=ref["official_name"],
        alpha2=ref["alpha2"],
        alpha3=ref["alpha3"],
        numeric_code=ref["numeric_code"],
        region=ref["region"],
        subregion=ref["subregion"],
        coverage_status=CoverageStatus.not_started.value,
    )
    db.add(country)
    await db.flush()
    return country


async def seed_all_countries(db: AsyncSession) -> dict[str, Country]:
    """Idempotently seed all 54 African countries from data/countries.json."""
    existing_rows = (await db.execute(select(Country))).scalars().all()
    by_code = {row.alpha2.upper(): row for row in existing_rows}

    for code, ref in load_country_reference_map().items():
        if code not in by_code:
            country = Country(
                name=ref["name"],
                official_name=ref["official_name"],
                alpha2=ref["alpha2"],
                alpha3=ref["alpha3"],
                numeric_code=ref["numeric_code"],
                region=ref["region"],
                subregion=ref["subregion"],
                coverage_status=CoverageStatus.not_started.value,
            )
            db.add(country)
            by_code[code] = country

    await db.flush()
    return by_code


async def _unique_slug(
    db: AsyncSession, name: str, alpha2: str, legacy_id: int, exclude_id: str | None = None
) -> str:
    try:
        base_slug = slugify_institution(name, alpha2)
    except ValueError:
        base_slug = f"institution-{legacy_id}-{alpha2.lower()}"

    candidate = base_slug
    existing = (
        await db.execute(select(Institution).where(Institution.slug == candidate))
    ).scalar_one_or_none()
    if existing is not None and existing.id != exclude_id:
        candidate = f"{base_slug}-{legacy_id}"
    return candidate


async def sync_university_to_canonical(
    db: AsyncSession,
    university: University,
    *,
    actor: str = "legacy_api",
) -> Institution:
    """Synchronize a legacy University row into canonical Institution, Campus, and Domain tables."""
    country = await ensure_country(db, university.alpha_two_code or "UG")
    ownership = _LEGACY_TYPE_TO_OWNERSHIP.get(university.type, OwnershipType.unknown.value)
    primary_website = university.web_pages[0] if university.web_pages else None
    normalized_name = normalize_search_text(university.name)
    target_status = (
        InstitutionStatus.active.value if university.is_active else InstitutionStatus.inactive.value
    )

    institution = (
        await db.execute(
            select(Institution).where(Institution.legacy_university_id == university.id)
        )
    ).scalar_one_or_none()

    if institution is None:
        institution = (
            await db.execute(
                select(Institution).where(
                    Institution.country_id == country.id,
                    Institution.name_normalized == normalized_name,
                )
            )
        ).scalar_one_or_none()

    if institution is None:
        aua_id = await next_aua_id(db, country.alpha2)
        slug = await _unique_slug(db, university.name, country.alpha2, university.id)
        institution = Institution(
            aua_id=aua_id,
            legacy_university_id=university.id,
            slug=slug,
            name=university.name,
            official_name=university.name,
            name_normalized=normalized_name,
            abbreviation=university.abbrev,
            country_id=country.id,
            institution_type=InstitutionType.university.value,
            ownership=ownership,
            established_year=university.established,
            status=target_status,
            verification_status=VerificationStatus.partially_verified.value,
            primary_website=primary_website,
            logo_url=university.logo_url,
            is_active=university.is_active,
        )
        db.add(institution)
        await db.flush()
        db.add(
            ChangeLog(
                entity_type="institution",
                entity_id=institution.aua_id,
                institution_id=institution.id,
                field_name="record",
                previous_value=None,
                new_value=university.name,
                actor=actor,
                review_status=ReviewStatus.auto_applied.value,
                is_public=True,
            )
        )
    else:
        tracked_changes: list[tuple[str, str | None, str | None]] = []
        if institution.name != university.name:
            tracked_changes.append(("name", institution.name, university.name))
        if institution.ownership != ownership:
            tracked_changes.append(("ownership", institution.ownership, ownership))
        if institution.is_active != university.is_active:
            tracked_changes.append(
                ("is_active", str(institution.is_active).lower(), str(university.is_active).lower())
            )
        if institution.primary_website != primary_website:
            tracked_changes.append(
                ("primary_website", institution.primary_website, primary_website)
            )

        institution.legacy_university_id = university.id
        institution.name = university.name
        institution.official_name = university.name
        institution.name_normalized = normalized_name
        institution.abbreviation = university.abbrev
        institution.country_id = country.id
        institution.ownership = ownership
        institution.established_year = university.established
        institution.status = target_status
        institution.primary_website = primary_website
        institution.logo_url = university.logo_url
        institution.is_active = university.is_active
        institution.slug = await _unique_slug(
            db, university.name, country.alpha2, university.id, exclude_id=institution.id
        )

        for field_name, old_val, new_val in tracked_changes:
            db.add(
                ChangeLog(
                    entity_type="institution",
                    entity_id=institution.aua_id,
                    institution_id=institution.id,
                    field_name=field_name,
                    previous_value=old_val,
                    new_value=new_val,
                    actor=actor,
                    review_status=ReviewStatus.auto_applied.value,
                    is_public=True,
                )
            )

    if university.is_active and country.coverage_status == CoverageStatus.not_started.value:
        country.coverage_status = CoverageStatus.published.value

    # Sync main campus
    main_campus = (
        await db.execute(
            select(Campus).where(
                Campus.institution_id == institution.id,
                Campus.is_main_campus.is_(True),
            )
        )
    ).scalar_one_or_none()
    if main_campus is None:
        db.add(
            Campus(
                institution_id=institution.id,
                name="Main Campus",
                campus_type=CampusType.main.value,
                city=university.location,
                city_normalized=normalize_search_text(university.location),
                latitude=university.latitude,
                longitude=university.longitude,
                is_main_campus=True,
                status=target_status,
            )
        )
    else:
        main_campus.city = university.location
        main_campus.city_normalized = normalize_search_text(university.location)
        main_campus.latitude = university.latitude
        main_campus.longitude = university.longitude
        main_campus.status = target_status

    # Sync domains while preserving existing verification metadata
    desired_domains: list[str] = []
    for raw_domain in university.domains or []:
        try:
            normalized = normalize_domain(raw_domain)
        except ValueError:
            normalized = raw_domain.strip().lower()
        if normalized and normalized not in desired_domains:
            desired_domains.append(normalized)

    existing_domains = (
        (await db.execute(select(Domain).where(Domain.institution_id == institution.id)))
        .scalars()
        .all()
    )
    existing_by_host = {row.domain: row for row in existing_domains}

    for host, row in existing_by_host.items():
        if host not in desired_domains:
            await db.delete(row)

    for idx, host in enumerate(desired_domains):
        is_primary = idx == 0
        domain_type = DomainType.primary.value if is_primary else DomainType.secondary.value
        existing_row = existing_by_host.get(host)
        if existing_row is None:
            db.add(
                Domain(
                    institution_id=institution.id,
                    domain=host,
                    domain_type=domain_type,
                    verification_status=DomainVerificationStatus.unverified.value,
                    is_primary=is_primary,
                )
            )
        else:
            existing_row.is_primary = is_primary
            existing_row.domain_type = domain_type

    await db.flush()
    return institution


async def backfill_universities_to_canonical(
    db: AsyncSession, *, actor: str = "seed_migration"
) -> int:
    """Seed all African countries and sync every legacy University row to canonical tables."""
    await seed_all_countries(db)
    universities = (
        (await db.execute(select(University).order_by(University.id.asc()))).scalars().all()
    )
    for uni in universities:
        await sync_university_to_canonical(db, uni, actor=actor)
    return len(universities)
