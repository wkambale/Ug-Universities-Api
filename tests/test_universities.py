import pytest


@pytest.fixture
def make_university():
    def _make(**kwargs):
        defaults = {
            "name": "Test University",
            "location": "Kampala",
            "type": "private",
            "domains": ["test.edu"],
            "web_pages": ["http://test.edu"],
        }
        return {**defaults, **kwargs}

    return _make


@pytest.mark.asyncio
async def test_create_university_no_auth(client, make_university):
    """Write endpoints should return 401 without a bearer token."""
    data = make_university()
    response = await client.post("/api/v1/universities/", json=data)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_university_invalid_token(client, make_university):
    """Write endpoints should return 403 with an invalid bearer token."""
    data = make_university()
    response = await client.post(
        "/api/v1/universities/",
        json=data,
        headers={"Authorization": "Bearer wrong-token"},
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_university(client, admin_headers, make_university):
    """Create a university with a valid admin token."""
    data = make_university()
    response = await client.post("/api/v1/universities/", json=data, headers=admin_headers)
    assert response.status_code == 201
    assert response.json()["data"]["name"] == "Test University"
    assert response.json()["data"]["is_active"] is True


@pytest.mark.asyncio
async def test_list_universities(client, admin_headers, make_university):
    """List endpoint should return paginated results."""
    await client.post(
        "/api/v1/universities/",
        json=make_university(name="Makerere", type="public"),
        headers=admin_headers,
    )
    await client.post(
        "/api/v1/universities/",
        json=make_university(name="KIU", type="private"),
        headers=admin_headers,
    )

    response = await client.get("/api/v1/universities/")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 2
    assert len(data["results"]) == 2
    assert data["status"] == "success"


@pytest.mark.asyncio
async def test_get_university(client, admin_headers, make_university):
    """Retrieve a single university by ID."""
    c_res = await client.post(
        "/api/v1/universities/", json=make_university(), headers=admin_headers
    )
    u_id = c_res.json()["data"]["id"]

    response = await client.get(f"/api/v1/universities/{u_id}")
    assert response.status_code == 200
    assert response.json()["data"]["id"] == u_id


@pytest.mark.asyncio
async def test_get_university_not_found(client):
    """Should return 404 for non-existent university."""
    response = await client.get("/api/v1/universities/99999")
    assert response.status_code == 404
    assert response.json()["status"] == "error"


@pytest.mark.asyncio
async def test_update_university_put(client, admin_headers, make_university):
    """Full update (PUT) replaces the entire record and resets omitted optional fields."""
    c_res = await client.post(
        "/api/v1/universities/",
        json=make_university(
            abbrev="TU",
            latitude=0.33,
            longitude=32.56,
            established=1999,
            logo_url="https://test.edu/logo.png",
        ),
        headers=admin_headers,
    )
    u_id = c_res.json()["data"]["id"]

    put_data = {
        "name": "Updated University",
        "location": "Entebbe",
        "type": "public",
    }
    put_res = await client.put(f"/api/v1/universities/{u_id}", json=put_data, headers=admin_headers)
    assert put_res.status_code == 200
    updated = put_res.json()["data"]
    assert updated["name"] == "Updated University"
    assert updated["location"] == "Entebbe"
    assert updated["abbrev"] is None
    assert updated["latitude"] is None
    assert updated["longitude"] is None
    assert updated["established"] is None
    assert updated["logo_url"] is None
    assert updated["domains"] == []
    assert updated["web_pages"] == []

    # PUT must reject payloads missing required fields
    bad_put = await client.put(
        f"/api/v1/universities/{u_id}",
        json={"name": "Missing Required"},
        headers=admin_headers,
    )
    assert bad_put.status_code == 422

    # PUT on unknown ID returns 404
    missing_put = await client.put(
        "/api/v1/universities/99999",
        json=put_data,
        headers=admin_headers,
    )
    assert missing_put.status_code == 404


@pytest.mark.asyncio
async def test_update_university_patch(client, admin_headers, make_university):
    """Partial update (PATCH) of an existing university."""
    c_res = await client.post(
        "/api/v1/universities/", json=make_university(), headers=admin_headers
    )
    u_id = c_res.json()["data"]["id"]

    patch_res = await client.patch(
        f"/api/v1/universities/{u_id}", json={"name": "New Name"}, headers=admin_headers
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["data"]["name"] == "New Name"
    # Original fields should be preserved
    assert patch_res.json()["data"]["location"] == "Kampala"


@pytest.mark.asyncio
async def test_update_not_found(client, admin_headers):
    """Update a non-existent university should return 404."""
    res = await client.patch(
        "/api/v1/universities/99999", json={"name": "Ghost"}, headers=admin_headers
    )
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_delete_university(client, admin_headers, make_university):
    """Soft-delete sets is_active=False; university no longer appears in default list."""
    c_res = await client.post(
        "/api/v1/universities/", json=make_university(), headers=admin_headers
    )
    u_id = c_res.json()["data"]["id"]

    del_res = await client.delete(f"/api/v1/universities/{u_id}", headers=admin_headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"

    # Verify soft delete: default list hides inactive records
    get_res = await client.get("/api/v1/universities/")
    assert get_res.json()["count"] == 0

    # But querying with is_active=false should show it
    inactive_res = await client.get("/api/v1/universities/?is_active=false")
    assert inactive_res.json()["count"] == 1


@pytest.mark.asyncio
async def test_delete_not_found(client, admin_headers):
    """Delete a non-existent university should return 404."""
    res = await client.delete("/api/v1/universities/99999", headers=admin_headers)
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_delete_without_auth(client, admin_headers, make_university):
    """Delete without token should return 401."""
    c_res = await client.post(
        "/api/v1/universities/", json=make_university(), headers=admin_headers
    )
    u_id = c_res.json()["data"]["id"]

    del_res = await client.delete(f"/api/v1/universities/{u_id}")
    assert del_res.status_code == 401


@pytest.mark.asyncio
async def test_patch_can_restore_soft_deleted_university_and_rejects_null_required_fields(
    client, admin_headers, make_university
):
    """PATCH supports reactivating soft-deleted records and rejects explicit nulls on required columns."""
    c_res = await client.post(
        "/api/v1/universities/", json=make_university(), headers=admin_headers
    )
    u_id = c_res.json()["data"]["id"]

    await client.delete(f"/api/v1/universities/{u_id}", headers=admin_headers)
    assert (await client.get("/api/v1/universities/")).json()["count"] == 0

    restore_res = await client.patch(
        f"/api/v1/universities/{u_id}",
        json={
            "is_active": True,
            "abbrev": "  TU  ",
            "location": "  Entebbe  ",
            "domains": ["TEST.AC.UG"],
            "web_pages": ["https://test.ac.ug/"],
            "logo_url": "https://test.ac.ug/logo.png",
        },
        headers=admin_headers,
    )
    assert restore_res.status_code == 200
    restored = restore_res.json()["data"]
    assert restored["is_active"] is True
    assert restored["abbrev"] == "TU"
    assert restored["location"] == "Entebbe"
    assert restored["domains"] == ["test.ac.ug"]
    assert restored["web_pages"] == ["https://test.ac.ug/"]
    assert restored["logo_url"] == "https://test.ac.ug/logo.png"
    assert (await client.get("/api/v1/universities/")).json()["count"] == 1

    null_res = await client.patch(
        f"/api/v1/universities/{u_id}",
        json={"name": None},
        headers=admin_headers,
    )
    assert null_res.status_code == 422


@pytest.mark.asyncio
async def test_duplicate_name_returns_409_across_post_put_and_patch(
    client, admin_headers, make_university
):
    """Duplicate university names return 409 Conflict across POST, PUT, and PATCH."""
    first = await client.post(
        "/api/v1/universities/",
        json=make_university(name="Makerere University"),
        headers=admin_headers,
    )
    assert first.status_code == 201

    dup_post = await client.post(
        "/api/v1/universities/",
        json=make_university(name="Makerere University"),
        headers=admin_headers,
    )
    assert dup_post.status_code == 409
    assert dup_post.json()["status"] == "error"
    assert dup_post.json()["code"] == 409

    second = await client.post(
        "/api/v1/universities/",
        json=make_university(name="Kyambogo University"),
        headers=admin_headers,
    )
    assert second.status_code == 201
    second_id = second.json()["data"]["id"]

    dup_put = await client.put(
        f"/api/v1/universities/{second_id}",
        json=make_university(name="Makerere University"),
        headers=admin_headers,
    )
    assert dup_put.status_code == 409

    dup_patch = await client.patch(
        f"/api/v1/universities/{second_id}",
        json={"name": "Makerere University"},
        headers=admin_headers,
    )
    assert dup_patch.status_code == 409

    # Session rolled back cleanly and remains usable
    check = await client.get(f"/api/v1/universities/{second_id}")
    assert check.status_code == 200
    assert check.json()["data"]["name"] == "Kyambogo University"


@pytest.mark.asyncio
async def test_schema_validation_enforces_bounds_urls_and_domains(
    client, admin_headers, make_university
):
    """Create and update payloads validate lengths, coordinates, years, URLs, and domains."""
    valid_res = await client.post(
        "/api/v1/universities/",
        json=make_university(
            name="  Mbarara University  ",
            abbrev="   ",
            domains=["MUST.AC.UG", "must.ac.ug"],
            web_pages=["https://www.must.ac.ug/", "https://www.must.ac.ug/"],
            logo_url="https://www.must.ac.ug/logo.png",
            established=1989,
            latitude=-0.616,
            longitude=30.656,
        ),
        headers=admin_headers,
    )
    assert valid_res.status_code == 201
    created = valid_res.json()["data"]
    assert created["name"] == "Mbarara University"
    assert created["abbrev"] is None
    assert created["domains"] == ["must.ac.ug"]
    assert created["web_pages"] == ["https://www.must.ac.ug/"]

    invalid_payloads = [
        make_university(name="   "),
        make_university(name="A" * 256),
        make_university(location="   "),
        make_university(location="K" * 101),
        make_university(abbrev="A" * 21),
        make_university(latitude=95.0),
        make_university(longitude=-181.0),
        make_university(established=1750),
        make_university(established=2200),
        make_university(domains=["-bad.ac.ug"]),
        make_university(domains=["not a domain"]),
        make_university(web_pages=["javascript:alert(1)"]),
        make_university(web_pages=["ftp://example.org"]),
        make_university(web_pages=["https://bad host.org"]),
        make_university(logo_url="javascript:alert(1)"),
    ]
    for payload in invalid_payloads:
        res = await client.post("/api/v1/universities/", json=payload, headers=admin_headers)
        assert res.status_code == 422, (
            f"Expected 422 for payload {payload!r}, got {res.status_code}"
        )
