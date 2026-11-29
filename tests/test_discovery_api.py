from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from app.catalog.compat import ensure_country
from app.catalog.enums import AccreditationStatus, AuthorityType, SourceType
from app.catalog.models import AccreditationRecord, Institution, RegulatoryAuthority, Source


@pytest.mark.asyncio
async def test_countries_domains_and_accreditation_endpoints(client, admin_headers, db_session):
    """Countries, domain lookup, and accreditation endpoints return verified typed data."""
    # Listing countries seeds and returns all 54 African countries
    countries_res = await client.get("/api/v1/countries")
    assert countries_res.status_code == 200
    assert len(countries_res.json()["data"]) == 54

    east_res = await client.get("/api/v1/countries", params={"subregion": "Eastern Africa"})
    assert east_res.status_code == 200
    assert len(east_res.json()["data"]) == 18

    # Create a Ugandan institution with a verified domain
    create_res = await client.post(
        "/api/v1/institutions",
        json={
            "name": "Makerere University",
            "abbreviation": "MAK",
            "country": "UG",
            "institution_type": "university",
            "ownership": "public",
            "verification_status": "verified",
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
    assert create_res.status_code == 201
    mak_id = create_res.json()["data"]["id"]

    # Attach authority, source, and accreditation record
    ug = await ensure_country(db_session, "UG")
    nche = RegulatoryAuthority(
        country_id=ug.id,
        name="National Council for Higher Education",
        abbreviation="NCHE",
        website="https://unche.or.ug/",
        authority_type=AuthorityType.national_council.value,
    )
    src = Source(
        source_type=SourceType.regulatory_authority.value,
        source_name="NCHE Accredited Register",
        source_url="https://unche.or.ug/",
        publisher="NCHE",
        accessed_at=datetime.now(UTC),
    )
    db_session.add_all([nche, src])
    await db_session.flush()
    mak_row = (
        await db_session.execute(select(Institution).where(Institution.aua_id == mak_id))
    ).scalar_one()
    db_session.add(
        AccreditationRecord(
            institution_id=mak_row.id,
            authority_id=nche.id,
            status=AccreditationStatus.accredited.value,
            accreditation_type="Chartered Public University",
            valid_from=date(1970, 7, 1),
            source_id=src.id,
        )
    )
    await db_session.commit()

    # Country detail, institutions, and stats (supports alpha-2 and alpha-3)
    ug_detail = await client.get("/api/v1/countries/UGA")
    assert ug_detail.status_code == 200
    assert ug_detail.json()["data"]["code"] == "UG"
    assert ug_detail.json()["data"]["institution_count"] == 1
    assert ug_detail.json()["data"]["authorities"][0]["abbreviation"] == "NCHE"

    ug_insts = await client.get("/api/v1/countries/UG/institutions", params={"ownership": "public"})
    assert ug_insts.status_code == 200
    assert ug_insts.json()["meta"]["count"] == 1

    ug_stats = await client.get("/api/v1/countries/UG/stats")
    assert ug_stats.status_code == 200
    stats_data = ug_stats.json()["data"]
    assert stats_data["active_institutions"] == 1
    assert stats_data["verified_domains"] == 1
    assert stats_data["authorities_count"] == 1

    missing_country = await client.get("/api/v1/countries/ZZ")
    assert missing_country.status_code == 404

    # Domains directory and domain lookup (exact, URL/email, parent subdomain, unmatched, invalid)
    dom_list = await client.get("/api/v1/domains", params={"country": "UG", "is_primary": "true"})
    assert dom_list.status_code == 200
    assert dom_list.json()["meta"]["count"] == 1

    lookup_exact = await client.get(
        "/api/v1/domains/lookup", params={"domain": "HTTPS://WWW.MAK.AC.UG/"}
    )
    assert lookup_exact.status_code == 200
    exact_data = lookup_exact.json()["data"]
    assert exact_data["matched"] is True
    assert exact_data["match_type"] == "exact"
    assert exact_data["institution"]["id"] == mak_id
    assert "student" in exact_data["disclaimer"].lower()

    lookup_sub = await client.get(
        "/api/v1/domains/lookup", params={"domain": "alice@students.mak.ac.ug"}
    )
    assert lookup_sub.status_code == 200
    assert lookup_sub.json()["data"]["matched"] is True
    assert lookup_sub.json()["data"]["match_type"] == "parent_domain"

    lookup_unknown = await client.get(
        "/api/v1/domains/lookup", params={"domain": "unknown-school.example.org"}
    )
    assert lookup_unknown.status_code == 200
    assert lookup_unknown.json()["data"]["matched"] is False
    assert lookup_unknown.json()["data"]["match_type"] == "unmatched"
    assert lookup_unknown.json()["data"]["institution"] is None

    lookup_invalid = await client.get("/api/v1/domains/lookup", params={"domain": "not a domain"})
    assert lookup_invalid.status_code == 422

    # Accreditation authorities, statuses, and search
    auth_res = await client.get("/api/v1/accreditation/authorities", params={"country": "UG"})
    assert auth_res.status_code == 200
    assert len(auth_res.json()["data"]) == 1

    statuses_res = await client.get("/api/v1/accreditation/statuses")
    assert statuses_res.status_code == 200
    status_names = {item["status"] for item in statuses_res.json()["data"]}
    assert {"accredited", "provisionally_accredited", "not_verified", "unknown"}.issubset(
        status_names
    )

    acc_search = await client.get(
        "/api/v1/accreditation/search",
        params={"country": "UG", "status": "accredited", "authority": "NCHE", "q": "Chartered"},
    )
    assert acc_search.status_code == 200
    assert acc_search.json()["meta"]["count"] == 1
    assert acc_search.json()["data"][0]["validity_disclosed"] is True
    assert acc_search.json()["data"][0]["accreditation_type"] == "Chartered Public University"
