from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.catalog.compat import ensure_country
from app.catalog.enums import (
    AccreditationStatus,
    AuthorityType,
    InstitutionStatus,
    SourceType,
)
from app.catalog.models import (
    AccreditationRecord,
    Institution,
    InstitutionIdentifier,
    InstitutionMerger,
    InstitutionSource,
    RegulatoryAuthority,
    Source,
)


@pytest.mark.asyncio
async def test_institutions_crud_subresources_filtering_and_search(
    client, admin_headers, db_session
):
    """Canonical institutions API supports CRUD, multi-campus, filtering, pagination, and accent search."""
    # Unauthorized write fails closed with 401
    unauth = await client.post(
        "/api/v1/institutions",
        json={"name": "Makerere University", "country": "UG"},
    )
    assert unauth.status_code == 401

    # Unsupported country code fails cleanly with 400
    bad_country = await client.post(
        "/api/v1/institutions",
        json={"name": "Unknown Uni", "country": "XX"},
        headers=admin_headers,
    )
    assert bad_country.status_code == 400

    # Create Ugandan institution with campus and domain
    res_ug = await client.post(
        "/api/v1/institutions",
        json={
            "name": "Makerere University",
            "abbreviation": "MAK",
            "country": "UG",
            "institution_type": "university",
            "ownership": "public",
            "established_year": 1922,
            "verification_status": "verified",
            "primary_website": "https://www.mak.ac.ug/",
            "alternative_names": ["Makerere"],
            "former_names": ["Makerere College"],
            "campuses": [
                {
                    "name": "Main Campus",
                    "campus_type": "main",
                    "city": "Kampala",
                    "region": "Central",
                    "latitude": 0.33375,
                    "longitude": 32.56752,
                    "is_main_campus": True,
                }
            ],
            "domains": [
                {
                    "domain": "mak.ac.ug",
                    "domain_type": "primary",
                    "verification_status": "verified",
                    "is_primary": True,
                }
            ],
        },
        headers=admin_headers,
    )
    assert res_ug.status_code == 201
    ug_body = res_ug.json()
    assert ug_body["meta"]["api_version"] == "v1"
    mak_id = ug_body["data"]["id"]
    assert mak_id == "AUA-UG-000001"

    # Create Ivorian institution with accents
    res_ci = await client.post(
        "/api/v1/institutions",
        json={
            "name": "Université Félix Houphouët-Boigny",
            "abbreviation": "UFHB",
            "country": "CI",
            "institution_type": "university",
            "ownership": "public",
            "verification_status": "partially_verified",
            "campuses": [
                {
                    "name": "Cocody Campus",
                    "campus_type": "main",
                    "city": "Abidjan",
                    "region": "Abidjan",
                    "is_main_campus": True,
                }
            ],
            "domains": [
                {
                    "domain": "univ-fhb.edu.ci",
                    "domain_type": "primary",
                    "verification_status": "unverified",
                    "is_primary": True,
                }
            ],
        },
        headers=admin_headers,
    )
    assert res_ci.status_code == 201
    ci_id = res_ci.json()["data"]["id"]
    assert ci_id == "AUA-CI-000001"

    # Add a second campus to Makerere
    add_campus = await client.post(
        f"/api/v1/institutions/{mak_id}/campuses",
        json={
            "name": "Jinja Campus",
            "campus_type": "branch",
            "city": "Jinja",
            "region": "Eastern",
        },
        headers=admin_headers,
    )
    assert add_campus.status_code == 201

    campuses_res = await client.get(f"/api/v1/institutions/{mak_id}/campuses")
    assert campuses_res.status_code == 200
    assert len(campuses_res.json()["data"]) == 2

    # Attach authority, source, and accreditation record directly to test subresources and filter
    from sqlalchemy import select

    mak_row = (
        await db_session.execute(select(Institution).where(Institution.aua_id == mak_id))
    ).scalar_one()
    ug_country = await ensure_country(db_session, "UG")
    nche = RegulatoryAuthority(
        country_id=ug_country.id,
        name="National Council for Higher Education",
        abbreviation="NCHE",
        authority_type=AuthorityType.national_council.value,
    )
    src = Source(
        source_type=SourceType.regulatory_authority.value,
        source_name="NCHE Register",
        source_url="https://unche.or.ug/",
        publisher="NCHE",
        accessed_at=datetime.now(UTC),
    )
    db_session.add_all([nche, src])
    await db_session.flush()
    db_session.add(
        AccreditationRecord(
            institution_id=mak_row.id,
            authority_id=nche.id,
            status=AccreditationStatus.accredited.value,
            accreditation_type="Public university",
            source_id=src.id,
        )
    )
    db_session.add(InstitutionSource(institution_id=mak_row.id, source_id=src.id))
    await db_session.commit()

    assert len((await client.get(f"/api/v1/institutions/{mak_id}/domains")).json()["data"]) == 1
    assert (
        len((await client.get(f"/api/v1/institutions/{mak_id}/accreditation")).json()["data"]) == 1
    )
    assert len((await client.get(f"/api/v1/institutions/{mak_id}/sources")).json()["data"]) == 1

    # Filtering by country, accreditation_status, has_verified_domain, city, region
    res_filt = await client.get(
        "/api/v1/institutions",
        params={
            "country": "UG",
            "ownership": "public",
            "accreditation_status": "accredited",
            "has_verified_domain": "true",
            "city": "Jinja",
            "region": "Eastern",
            "ordering": "-established_year",
            "page_size": 1,
        },
    )
    assert res_filt.status_code == 200
    assert res_filt.json()["meta"]["count"] == 1
    assert res_filt.json()["data"][0]["id"] == mak_id

    # Invalid ordering rejected with 422
    bad_order = await client.get("/api/v1/institutions", params={"ordering": "__class__"})
    assert bad_order.status_code == 422

    # Accent-insensitive and former-name search
    search_accent = await client.get("/api/v1/institutions/search", params={"q": "felix houphouet"})
    assert search_accent.status_code == 200
    assert search_accent.json()["meta"]["count"] == 1
    assert search_accent.json()["data"][0]["id"] == ci_id

    search_former = await client.get(
        "/api/v1/institutions/search", params={"q": "Makerere College"}
    )
    assert search_former.status_code == 200
    assert search_former.json()["data"][0]["id"] == mak_id

    # PATCH updates attributes while keeping AUA ID permanent
    patch_res = await client.patch(
        f"/api/v1/institutions/{mak_id}",
        json={"description": "Flagship public university in Uganda."},
        headers=admin_headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["id"] == mak_id
    assert patch_res.json()["data"]["description"] == "Flagship public university in Uganda."


@pytest.mark.asyncio
async def test_resolve_endpoint_handles_aua_slug_external_former_name_and_merger(
    client, admin_headers, db_session
):
    """GET /api/v1/resolve/{identifier} resolves AUA IDs, slugs, external IDs, former names, and mergers."""
    from sqlalchemy import select

    res_target = await client.post(
        "/api/v1/institutions",
        json={
            "name": "Kyambogo University",
            "abbreviation": "KYU",
            "country": "UG",
            "ownership": "public",
            "former_names": ["Institute of Teacher Education Kyambogo"],
        },
        headers=admin_headers,
    )
    assert res_target.status_code == 201
    kyu_id = res_target.json()["data"]["id"]
    kyu_slug = res_target.json()["data"]["slug"]

    res_old = await client.post(
        "/api/v1/institutions",
        json={
            "name": "Uganda Polytechnic Kyambogo",
            "country": "UG",
            "ownership": "public",
            "status": InstitutionStatus.merged.value,
        },
        headers=admin_headers,
    )
    assert res_old.status_code == 201
    old_id = res_old.json()["data"]["id"]

    kyu_row = (
        await db_session.execute(select(Institution).where(Institution.aua_id == kyu_id))
    ).scalar_one()
    old_row = (
        await db_session.execute(select(Institution).where(Institution.aua_id == old_id))
    ).scalar_one()

    db_session.add(
        InstitutionIdentifier(
            institution_id=kyu_row.id,
            scheme="ror",
            identifier_value="012345abc",
        )
    )
    db_session.add(
        InstitutionMerger(
            source_institution_id=old_row.id,
            target_institution_id=kyu_row.id,
            effective_date=date(2003, 1, 1),
            notes="Merged into Kyambogo University.",
        )
    )
    await db_session.commit()

    # 1. AUA ID
    r1 = await client.get(f"/api/v1/resolve/{kyu_id.lower()}")
    assert r1.status_code == 200
    assert r1.json()["data"]["matched_by"] == "aua_id"
    assert r1.json()["data"]["institution"]["id"] == kyu_id

    # 2. Slug
    r2 = await client.get(f"/api/v1/resolve/{kyu_slug}")
    assert r2.status_code == 200
    assert r2.json()["data"]["matched_by"] == "slug"

    # 3. External identifier
    r3 = await client.get("/api/v1/resolve/ror:012345abc")
    assert r3.status_code == 200
    assert r3.json()["data"]["matched_by"] == "external_identifier"
    assert r3.json()["data"]["institution"]["id"] == kyu_id

    # 4. Former name
    r4 = await client.get("/api/v1/resolve/Institute%20of%20Teacher%20Education%20Kyambogo")
    assert r4.status_code == 200
    assert r4.json()["data"]["matched_by"] == "former_name"
    assert r4.json()["data"]["institution"]["id"] == kyu_id

    # 5. Merger follows source -> target
    r5 = await client.get(f"/api/v1/resolve/{old_id}")
    assert r5.status_code == 200
    assert r5.json()["data"]["matched_by"] == "merger"
    assert r5.json()["data"]["merged_into"] == kyu_id
    assert r5.json()["data"]["institution"]["id"] == kyu_id

    # 6. Unknown identifier returns 404
    r6 = await client.get("/api/v1/resolve/AUA-UG-999999")
    assert r6.status_code == 404
