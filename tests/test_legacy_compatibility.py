from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.catalog.compat import backfill_universities_to_canonical
from app.catalog.models import Campus, ChangeLog, Country, Domain, Institution
from app.database import Base
from app.universities.models import University
from scripts.seed import seed


@pytest.mark.asyncio
async def test_legacy_crud_stays_synchronized_with_canonical_tables(
    client, admin_headers, db_session
):
    """POST, PUT, PATCH, and DELETE on /api/v1/universities/ keep canonical tables in sync."""
    create_res = await client.post(
        "/api/v1/universities/",
        json={
            "name": "Makerere University",
            "abbrev": "MAK",
            "location": "Kampala",
            "type": "public",
            "domains": ["mak.ac.ug", "news.mak.ac.ug"],
            "web_pages": ["https://www.mak.ac.ug/"],
            "latitude": 0.33375,
            "longitude": 32.56752,
            "established": 1922,
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201
    legacy_id = create_res.json()["data"]["id"]

    inst = (
        await db_session.execute(
            select(Institution).where(Institution.legacy_university_id == legacy_id)
        )
    ).scalar_one()
    original_aua_id = inst.aua_id
    assert original_aua_id == "AUA-UG-000001"
    assert inst.ownership == "public"
    assert inst.institution_type == "university"
    assert inst.primary_website == "https://www.mak.ac.ug/"

    campus = (
        await db_session.execute(
            select(Campus).where(Campus.institution_id == inst.id, Campus.is_main_campus.is_(True))
        )
    ).scalar_one()
    assert campus.city == "Kampala"
    assert campus.latitude == 0.33375

    domains = (
        (
            await db_session.execute(
                select(Domain).where(Domain.institution_id == inst.id).order_by(Domain.domain.asc())
            )
        )
        .scalars()
        .all()
    )
    assert [d.domain for d in domains] == ["mak.ac.ug", "news.mak.ac.ug"]
    assert any(d.domain == "mak.ac.ug" and d.is_primary for d in domains)

    # PUT replaces attributes and keeps permanent AUA ID immutable
    put_res = await client.put(
        f"/api/v1/universities/{legacy_id}",
        json={
            "name": "Makerere University Kampala",
            "location": "Makerere",
            "type": "public",
            "domains": ["mak.ac.ug"],
            "web_pages": ["https://mak.ac.ug/"],
        },
        headers=admin_headers,
    )
    assert put_res.status_code == 200
    await db_session.refresh(inst)
    assert inst.aua_id == original_aua_id
    assert inst.name == "Makerere University Kampala"
    assert inst.primary_website == "https://mak.ac.ug/"

    domains_after_put = (
        (await db_session.execute(select(Domain).where(Domain.institution_id == inst.id)))
        .scalars()
        .all()
    )
    assert [d.domain for d in domains_after_put] == ["mak.ac.ug"]

    # DELETE soft-deletes canonical institution and PATCH restores it
    del_res = await client.delete(f"/api/v1/universities/{legacy_id}", headers=admin_headers)
    assert del_res.status_code == 200
    await db_session.refresh(inst)
    assert inst.is_active is False
    assert inst.status == "inactive"

    restore_res = await client.patch(
        f"/api/v1/universities/{legacy_id}",
        json={"is_active": True},
        headers=admin_headers,
    )
    assert restore_res.status_code == 200
    await db_session.refresh(inst)
    assert inst.is_active is True
    assert inst.status == "active"

    # Change logs recorded creation and mutations
    logs = (
        (await db_session.execute(select(ChangeLog).where(ChangeLog.institution_id == inst.id)))
        .scalars()
        .all()
    )
    logged_fields = {log.field_name for log in logs}
    assert {"record", "name", "primary_website", "is_active"}.issubset(logged_fields)


@pytest.mark.asyncio
async def test_seed_and_backfill_populate_countries_and_canonical_institutions_idempotently(
    tmp_path: Path,
):
    """Seeding twice populates 54 countries and 47 canonical Uganda institutions with stable IDs."""
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'compat_seed.db'}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    await seed(session_factory=session_factory)
    async with session_factory() as db:
        country_count = (await db.execute(select(func.count(Country.id)))).scalar()
        inst_rows_1 = (
            (await db.execute(select(Institution).order_by(Institution.aua_id.asc())))
            .scalars()
            .all()
        )
        assert country_count == 54
        assert len(inst_rows_1) == 47
        first_id_map = {row.name: row.aua_id for row in inst_rows_1}

    # Re-run seed and explicit backfill: counts and AUA IDs must remain identical
    await seed(session_factory=session_factory)
    async with session_factory() as db:
        synced = await backfill_universities_to_canonical(db)
        await db.commit()
        assert synced == 47
        inst_rows_2 = (
            (await db.execute(select(Institution).order_by(Institution.aua_id.asc())))
            .scalars()
            .all()
        )
        assert len(inst_rows_2) == 47
        assert {row.name: row.aua_id for row in inst_rows_2} == first_id_map

        # Also verify direct University insert backfills cleanly
        extra = University(name="Standalone Legacy Uni", location="Soroti", type="private")
        db.add(extra)
        await db.flush()
        await backfill_universities_to_canonical(db)
        await db.commit()
        assert (await db.execute(select(func.count(Institution.id)))).scalar() == 48

    await engine.dispose()
