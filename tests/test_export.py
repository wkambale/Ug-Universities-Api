import csv
import io
import json

import pytest

from app.universities.router import _sanitize_csv_cell


@pytest.mark.asyncio
async def test_export_json(client, admin_headers):
    """JSON export should return valid JSON with all university data."""
    await client.post(
        "/api/v1/universities/",
        json={
            "name": "JSON Uni",
            "location": "Entebbe",
            "type": "public",
            "domains": ["json.edu"],
            "web_pages": ["http://json.edu"],
        },
        headers=admin_headers,
    )

    response = await client.get("/api/v1/universities/export/json")
    assert response.status_code == 200

    data = response.json()["data"]
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["name"] == "JSON Uni"

    # Verify it's valid parseable JSON
    parsed = json.loads(response.text)
    assert parsed["status"] == "success"


@pytest.mark.asyncio
async def test_export_json_multiple(client, admin_headers):
    """JSON export should include all universities."""
    for i in range(5):
        await client.post(
            "/api/v1/universities/",
            json={
                "name": f"Uni {i}",
                "location": "Kampala",
                "type": "private",
                "domains": [],
                "web_pages": [],
            },
            headers=admin_headers,
        )

    response = await client.get("/api/v1/universities/export/json")
    assert response.status_code == 200
    assert len(response.json()["data"]) == 5


@pytest.mark.asyncio
async def test_export_csv(client, admin_headers):
    """CSV export should return valid CSV with correct headers and data."""
    await client.post(
        "/api/v1/universities/",
        json={
            "name": "CSV Uni",
            "location": "Jinja",
            "type": "private",
            "domains": ["csv.edu"],
            "web_pages": ["http://csv.edu"],
        },
        headers=admin_headers,
    )

    response = await client.get("/api/v1/universities/export/csv")
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/csv")
    assert "attachment" in response.headers.get("Content-Disposition", "")

    csv_text = response.text
    assert "CSV Uni" in csv_text
    assert "csv.edu" in csv_text

    # Validate it's actually valid CSV
    reader = csv.DictReader(io.StringIO(csv_text))
    rows = list(reader)
    assert len(rows) == 1
    assert rows[0]["name"] == "CSV Uni"
    assert rows[0]["location"] == "Jinja"


@pytest.mark.asyncio
async def test_export_neutralizes_csv_formulas_and_filters_inactive(client, admin_headers):
    """CSV export neutralizes formula prefixes and both exports default to active rows."""
    create_res = await client.post(
        "/api/v1/universities/",
        json={
            "name": "=CMD|' /C calc'!A0",
            "abbrev": "+SUM(1,2)",
            "location": "@Kampala",
            "type": "private",
            "latitude": -0.613,
            "longitude": 30.654,
            "domains": ["safe.ac.ug"],
            "web_pages": ["https://safe.ac.ug"],
        },
        headers=admin_headers,
    )
    assert create_res.status_code == 201
    inactive_res = await client.post(
        "/api/v1/universities/",
        json={
            "name": "Archived Uni",
            "location": "Mbale",
            "type": "private",
            "domains": [],
            "web_pages": [],
        },
        headers=admin_headers,
    )
    await client.delete(
        f"/api/v1/universities/{inactive_res.json()['data']['id']}",
        headers=admin_headers,
    )

    json_res = await client.get("/api/v1/universities/export/json")
    assert json_res.status_code == 200
    assert "attachment; filename=uganda_universities.json" in json_res.headers.get(
        "Content-Disposition", ""
    )
    assert len(json_res.json()["data"]) == 1

    csv_res = await client.get("/api/v1/universities/export/csv")
    assert csv_res.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_res.text)))
    assert len(rows) == 1
    assert rows[0]["name"].startswith("'=")
    assert rows[0]["abbrev"].startswith("'+")
    assert rows[0]["location"].startswith("'@")
    # Negative numeric coordinates remain clean numbers
    assert rows[0]["latitude"] == "-0.613"

    # Direct verification of leading minus and whitespace-prefixed formula cells
    assert _sanitize_csv_cell("-evil.ac.ug") == "'-evil.ac.ug"
    assert _sanitize_csv_cell('\t=HYPERLINK("http://evil")') == '\'\t=HYPERLINK("http://evil")'
    assert _sanitize_csv_cell(-0.613) == -0.613

    inactive_json = await client.get("/api/v1/universities/export/json?is_active=false")
    assert len(inactive_json.json()["data"]) == 1
    assert inactive_json.json()["data"][0]["name"] == "Archived Uni"
