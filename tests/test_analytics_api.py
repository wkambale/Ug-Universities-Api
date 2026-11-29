from __future__ import annotations

import csv
import io
from datetime import date

import pytest

from app.catalog.models import ChangeLog


@pytest.mark.asyncio
async def test_geo_nearby_stats_changes_and_versioned_exports(client, admin_headers, db_session):
    """Geo nearby, continental stats, public change feed, and versioned exports work end-to-end."""
    # Create Kampala and Nairobi institutions with campus coordinates
    r_mak = await client.post(
        "/api/v1/institutions",
        json={
            "name": "Makerere University",
            "abbreviation": "MAK",
            "country": "UG",
            "ownership": "public",
            "verification_status": "verified",
            "campuses": [
                {
                    "name": "Main Campus",
                    "campus_type": "main",
                    "city": "Kampala",
                    "latitude": 0.33375,
                    "longitude": 32.56752,
                    "is_main_campus": True,
                }
            ],
            "domains": [
                {
                    "domain": "mak.ac.ug",
                    "verification_status": "verified",
                    "is_primary": True,
                }
            ],
        },
        headers=admin_headers,
    )
    assert r_mak.status_code == 201
    mak_id = r_mak.json()["data"]["id"]

    r_uon = await client.post(
        "/api/v1/institutions",
        json={
            "name": "=University of Nairobi",
            "abbreviation": "UoN",
            "country": "KE",
            "ownership": "public",
            "campuses": [
                {
                    "name": "Main Campus",
                    "campus_type": "main",
                    "city": "Nairobi",
                    "latitude": -1.2797,
                    "longitude": 36.8169,
                    "is_main_campus": True,
                }
            ],
            "domains": [{"domain": "uonbi.ac.ke", "is_primary": True}],
        },
        headers=admin_headers,
    )
    assert r_uon.status_code == 201

    # Geo endpoints
    geo_inst = await client.get("/api/v1/geo/institutions", params={"country": "UG"})
    assert geo_inst.status_code == 200
    assert len(geo_inst.json()["data"]) == 1
    assert geo_inst.json()["data"][0]["id"] == mak_id

    geo_camp = await client.get("/api/v1/geo/campuses", params={"city": "Nairobi"})
    assert geo_camp.status_code == 200
    assert len(geo_camp.json()["data"]) == 1

    # Nearby around Kampala (50 km catches Makerere, excludes Nairobi ~500 km away)
    nearby = await client.get(
        "/api/v1/geo/nearby",
        params={"lat": 0.3476, "lng": 32.5825, "radius_km": 50},
    )
    assert nearby.status_code == 200
    nearby_items = nearby.json()["data"]
    assert len(nearby_items) == 1
    assert nearby_items[0]["institution_id"] == mak_id
    assert nearby_items[0]["distance_km"] < 5.0

    # Invalid radius rejected with 422
    assert (
        await client.get("/api/v1/geo/nearby", params={"lat": 0.0, "lng": 32.0, "radius_km": 5000})
    ).status_code == 422

    # Continental stats endpoints
    st_countries = await client.get("/api/v1/stats/countries")
    assert st_countries.status_code == 200
    c_stats = st_countries.json()["data"]
    assert c_stats["countries_in_scope"] == 54
    assert c_stats["countries_with_published_data"] == 2

    st_inst = await client.get("/api/v1/stats/institutions")
    assert st_inst.status_code == 200
    assert st_inst.json()["data"]["active_institutions"] == 2
    assert st_inst.json()["data"]["verified_domains"] == 1
    assert st_inst.json()["data"]["total_campuses"] == 2

    st_acc = await client.get("/api/v1/stats/accreditation")
    assert st_acc.status_code == 200
    assert st_acc.json()["data"]["total_records"] == 0

    # Change feed hides non-public internal logs
    db_session.add(
        ChangeLog(
            entity_type="institution",
            entity_id=mak_id,
            field_name="internal_note",
            new_value="private admin metadata",
            actor="admin",
            is_public=False,
        )
    )
    await db_session.commit()

    changes_res = await client.get(
        "/api/v1/changes",
        params={"since": date(2020, 1, 1).isoformat(), "institution": mak_id},
    )
    assert changes_res.status_code == 200
    fields = {item["field_name"] for item in changes_res.json()["data"]}
    assert "record" in fields
    assert "internal_note" not in fields

    # Versioned JSON, CSV, and country exports
    exp_json = await client.get("/api/v1/export/json")
    assert exp_json.status_code == 200
    assert exp_json.headers["X-Dataset-Version"] == "1.0.0"
    assert "CC BY 4.0" in exp_json.headers["X-Data-Attribution"]
    assert exp_json.json()["meta"]["record_count"] == 2

    exp_csv = await client.get("/api/v1/export/csv", params={"country": "KE"})
    assert exp_csv.status_code == 200
    assert exp_csv.headers["Content-Type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(exp_csv.text)))
    assert len(rows) == 1
    assert rows[0]["name"].startswith("'=")
    assert rows[0]["latitude"] == "-1.2797"

    exp_ug = await client.get("/api/v1/export/countries/UGA", params={"format": "json"})
    assert exp_ug.status_code == 200
    assert exp_ug.json()["meta"]["country"] == "UG"
    assert exp_ug.json()["meta"]["record_count"] == 1

    exp_ug_csv = await client.get("/api/v1/export/countries/UG", params={"format": "csv"})
    assert exp_ug_csv.status_code == 200
    assert "attachment" in exp_ug_csv.headers["Content-Disposition"]

    assert (await client.get("/api/v1/export/countries/ZZ")).status_code == 404
