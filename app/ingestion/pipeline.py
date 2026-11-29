from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.catalog.compat import ensure_country, seed_all_countries
from app.catalog.datapack import CountryDataPack, CountrySourceRegister, SourceEntry
from app.catalog.enums import CoverageStatus, InstitutionStatus, ReviewStatus
from app.catalog.identifiers import normalize_search_text
from app.catalog.models import (
    AccreditationRecord,
    Campus,
    ChangeLog,
    Domain,
    Institution,
    InstitutionSource,
    RegulatoryAuthority,
    Source,
)
from app.ingestion.validator import (
    load_country_pack,
    load_source_register,
    validate_all_data_packs,
)


@dataclass
class IngestionReport:
    countries_seeded: int = 0
    authorities_synced: int = 0
    sources_synced: int = 0
    institutions_inserted: int = 0
    institutions_updated: int = 0
    campuses_synced: int = 0
    domains_synced: int = 0
    accreditations_synced: int = 0
    duplicate_warnings: int = 0


async def _upsert_source(db: AsyncSession, entry: SourceEntry) -> Source:
    existing = (
        await db.execute(
            select(Source).where(
                Source.source_name == entry.source_name,
                Source.publisher == entry.publisher,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        source = Source(
            source_type=entry.source_type.value,
            source_name=entry.source_name,
            source_url=entry.source_url,
            publisher=entry.publisher,
            accessed_at=entry.accessed_at,
            published_at=entry.published_at,
            license=entry.license,
            notes=entry.notes,
        )
        db.add(source)
        await db.flush()
        return source

    existing.source_type = entry.source_type.value
    existing.source_url = entry.source_url
    existing.accessed_at = entry.accessed_at
    existing.published_at = entry.published_at
    existing.license = entry.license
    existing.notes = entry.notes
    await db.flush()
    return existing


async def sync_source_register_to_db(
    db: AsyncSession,
    register: CountrySourceRegister,
    report: IngestionReport,
) -> dict[str, RegulatoryAuthority]:
    """Sync country authorities and source-mapped coverage state from a register file."""
    country = await ensure_country(db, register.country)
    if (
        country.coverage_status == CoverageStatus.not_started.value
        or register.coverage_status != CoverageStatus.not_started
    ):
        country.coverage_status = register.coverage_status.value

    authority_map: dict[str, RegulatoryAuthority] = {}
    for auth in register.authorities:
        existing = (
            await db.execute(
                select(RegulatoryAuthority).where(
                    RegulatoryAuthority.country_id == country.id,
                    RegulatoryAuthority.name == auth.name,
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            row = RegulatoryAuthority(
                country_id=country.id,
                name=auth.name,
                abbreviation=auth.abbreviation,
                website=auth.website,
                authority_type=auth.authority_type.value,
            )
            db.add(row)
            await db.flush()
            authority_map[auth.authority_key] = row
        else:
            existing.abbreviation = auth.abbreviation
            existing.website = auth.website
            existing.authority_type = auth.authority_type.value
            await db.flush()
            authority_map[auth.authority_key] = existing
        report.authorities_synced += 1

    for src in register.sources:
        await _upsert_source(db, src)
        report.sources_synced += 1

    return authority_map


async def sync_country_pack_to_db(
    db: AsyncSession,
    pack: CountryDataPack,
    *,
    authority_map: dict[str, RegulatoryAuthority] | None = None,
    report: IngestionReport | None = None,
    actor: str = "ingestion_pipeline",
) -> IngestionReport:
    """Idempotently synchronize a validated CountryDataPack into canonical database tables."""
    rep = report if report is not None else IngestionReport()
    auth_lookup = authority_map or {}
    country = await ensure_country(db, pack.metadata.country)
    country.coverage_status = pack.metadata.coverage_status.value

    source_map: dict[str, Source] = {}
    for src_entry in pack.sources:
        source_map[src_entry.source_key] = await _upsert_source(db, src_entry)
        rep.sources_synced += 1

    for entry in pack.institutions:
        existing = (
            await db.execute(select(Institution).where(Institution.aua_id == entry.aua_id))
        ).scalar_one_or_none()
        is_active = entry.status == InstitutionStatus.active
        norm_name = normalize_search_text(entry.name)

        if existing is None:
            inst = Institution(
                aua_id=entry.aua_id,
                slug=entry.slug,
                name=entry.name,
                official_name=entry.official_name,
                name_normalized=norm_name,
                abbreviation=entry.abbreviation,
                country_id=country.id,
                institution_type=entry.institution_type.value,
                ownership=entry.ownership.value,
                description=entry.description,
                established_year=entry.established_year,
                status=entry.status.value,
                verification_status=entry.verification_status.value,
                evidence_level=entry.evidence_level.value if entry.evidence_level else None,
                primary_website=entry.primary_website,
                logo_url=entry.logo_url,
                alternative_names=entry.alternative_names,
                former_names=entry.former_names,
                official_languages=entry.official_languages,
                emails=entry.emails,
                postal_address=entry.postal_address,
                social_urls=entry.social_urls,
                is_active=is_active,
            )
            db.add(inst)
            await db.flush()
            db.add(
                ChangeLog(
                    entity_type="institution",
                    entity_id=inst.aua_id,
                    institution_id=inst.id,
                    field_name="record",
                    previous_value=None,
                    new_value=inst.name,
                    actor=actor,
                    review_status=ReviewStatus.approved.value,
                    is_public=True,
                )
            )
            rep.institutions_inserted += 1
        else:
            inst = existing
            for field_name, new_val in (
                ("name", entry.name),
                ("ownership", entry.ownership.value),
                ("verification_status", entry.verification_status.value),
                ("primary_website", entry.primary_website),
            ):
                old_val = getattr(inst, field_name)
                if old_val != new_val:
                    db.add(
                        ChangeLog(
                            entity_type="institution",
                            entity_id=inst.aua_id,
                            institution_id=inst.id,
                            field_name=field_name,
                            previous_value=str(old_val) if old_val is not None else None,
                            new_value=str(new_val) if new_val is not None else None,
                            actor=actor,
                            review_status=ReviewStatus.approved.value,
                            is_public=True,
                        )
                    )
            inst.slug = entry.slug
            inst.name = entry.name
            inst.official_name = entry.official_name
            inst.name_normalized = norm_name
            inst.abbreviation = entry.abbreviation
            inst.country_id = country.id
            inst.institution_type = entry.institution_type.value
            inst.ownership = entry.ownership.value
            inst.description = entry.description
            inst.established_year = entry.established_year
            inst.status = entry.status.value
            inst.verification_status = entry.verification_status.value
            inst.evidence_level = entry.evidence_level.value if entry.evidence_level else None
            inst.primary_website = entry.primary_website
            inst.logo_url = entry.logo_url
            inst.alternative_names = entry.alternative_names
            inst.former_names = entry.former_names
            inst.official_languages = entry.official_languages
            inst.emails = entry.emails
            inst.postal_address = entry.postal_address
            inst.social_urls = entry.social_urls
            inst.is_active = is_active
            rep.institutions_updated += 1

        # Sync campuses by (institution_id, name)
        existing_campuses = {
            c.name: c
            for c in (await db.execute(select(Campus).where(Campus.institution_id == inst.id)))
            .scalars()
            .all()
        }
        for c_entry in entry.campuses:
            c_row = existing_campuses.get(c_entry.name)
            if c_row is None:
                db.add(
                    Campus(
                        institution_id=inst.id,
                        name=c_entry.name,
                        campus_type=c_entry.campus_type.value,
                        address=c_entry.address,
                        city=c_entry.city,
                        city_normalized=normalize_search_text(c_entry.city),
                        region=c_entry.region,
                        latitude=c_entry.latitude,
                        longitude=c_entry.longitude,
                        is_main_campus=c_entry.is_main_campus,
                        status=c_entry.status.value,
                    )
                )
            else:
                c_row.campus_type = c_entry.campus_type.value
                c_row.address = c_entry.address
                c_row.city = c_entry.city
                c_row.city_normalized = normalize_search_text(c_entry.city)
                c_row.region = c_entry.region
                c_row.latitude = c_entry.latitude
                c_row.longitude = c_entry.longitude
                c_row.is_main_campus = c_entry.is_main_campus
                c_row.status = c_entry.status.value
            rep.campuses_synced += 1

        # Sync domains by (institution_id, domain)
        existing_domains = {
            d.domain: d
            for d in (await db.execute(select(Domain).where(Domain.institution_id == inst.id)))
            .scalars()
            .all()
        }
        for d_entry in entry.domains:
            d_src = source_map.get(d_entry.source_key) if d_entry.source_key else None
            d_row = existing_domains.get(d_entry.domain)
            if d_row is None:
                db.add(
                    Domain(
                        institution_id=inst.id,
                        domain=d_entry.domain,
                        domain_type=d_entry.domain_type.value,
                        verification_status=d_entry.verification_status.value,
                        is_primary=d_entry.is_primary,
                        source_id=d_src.id if d_src else None,
                        last_verified_at=d_entry.last_verified_at,
                    )
                )
            else:
                d_row.domain_type = d_entry.domain_type.value
                d_row.verification_status = d_entry.verification_status.value
                d_row.is_primary = d_entry.is_primary
                d_row.source_id = d_src.id if d_src else d_row.source_id
                d_row.last_verified_at = d_entry.last_verified_at
            rep.domains_synced += 1

        # Sync accreditation records
        existing_accs = (
            (
                await db.execute(
                    select(AccreditationRecord).where(AccreditationRecord.institution_id == inst.id)
                )
            )
            .scalars()
            .all()
        )
        for idx, acc_entry in enumerate(entry.accreditation):
            auth_row = auth_lookup.get(acc_entry.authority_key) if acc_entry.authority_key else None
            src_row = source_map.get(acc_entry.source_key) if acc_entry.source_key else None
            if idx < len(existing_accs):
                acc_row = existing_accs[idx]
                acc_row.authority_id = auth_row.id if auth_row else None
                acc_row.status = acc_entry.status.value
                acc_row.accreditation_type = acc_entry.accreditation_type
                acc_row.valid_from = acc_entry.valid_from
                acc_row.valid_until = acc_entry.valid_until
                acc_row.source_id = src_row.id if src_row else None
                acc_row.last_verified_at = acc_entry.last_verified_at
                acc_row.notes = acc_entry.notes
            else:
                db.add(
                    AccreditationRecord(
                        institution_id=inst.id,
                        authority_id=auth_row.id if auth_row else None,
                        status=acc_entry.status.value,
                        accreditation_type=acc_entry.accreditation_type,
                        valid_from=acc_entry.valid_from,
                        valid_until=acc_entry.valid_until,
                        source_id=src_row.id if src_row else None,
                        last_verified_at=acc_entry.last_verified_at,
                        notes=acc_entry.notes,
                    )
                )
            rep.accreditations_synced += 1

        # Sync source links
        existing_links = {
            link.source_id
            for link in (
                await db.execute(
                    select(InstitutionSource).where(InstitutionSource.institution_id == inst.id)
                )
            )
            .scalars()
            .all()
        }
        for s_key in entry.source_keys:
            src_obj = source_map.get(s_key)
            if src_obj is not None and src_obj.id not in existing_links:
                db.add(
                    InstitutionSource(
                        institution_id=inst.id,
                        source_id=src_obj.id,
                        claim_scope="general",
                    )
                )
                existing_links.add(src_obj.id)

    await db.flush()
    return rep


async def sync_all_data_packs_to_db(
    db: AsyncSession, data_root: Path, *, actor: str = "ingestion_pipeline"
) -> IngestionReport:
    """Validate and idempotently ingest all African countries, registers, and data packs."""
    validation = validate_all_data_packs(data_root)
    if not validation.ok:
        raise ValueError("Data pack validation failed:\n" + "\n".join(validation.errors))

    report = IngestionReport(duplicate_warnings=len(validation.duplicate_candidates))
    countries = await seed_all_countries(db)
    report.countries_seeded = len(countries)

    authority_maps: dict[str, dict[str, RegulatoryAuthority]] = {}
    registers_dir = data_root / "sources" / "countries"
    if registers_dir.is_dir():
        for reg_path in sorted(registers_dir.glob("*.json")):
            register = load_source_register(reg_path)
            authority_maps[register.country] = await sync_source_register_to_db(
                db, register, report
            )

    packs_dir = data_root / "countries"
    if packs_dir.is_dir():
        for pack_dir in sorted(p for p in packs_dir.iterdir() if p.is_dir()):
            pack = load_country_pack(pack_dir)
            await sync_country_pack_to_db(
                db,
                pack,
                authority_map=authority_maps.get(pack.metadata.country),
                report=report,
                actor=actor,
            )

    await db.commit()
    return report
