from __future__ import annotations

import httpx
import pytest
from african_universities import (
    AfricanUniversitiesClient,
    AsyncAfricanUniversitiesClient,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
)


def _mock_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/api/v1/institutions":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": [
                    {
                        "id": "AUA-UG-000028",
                        "slug": "makerere-university-ug",
                        "name": "Makerere University",
                        "abbreviation": "MAK",
                        "country": {"code": "UG", "name": "Uganda", "subregion": "Eastern Africa"},
                        "institution_type": "university",
                        "ownership": "public",
                        "verification_status": "partially_verified",
                    }
                ],
                "pagination": {"page": 1, "page_size": 20, "total": 1, "total_pages": 1},
            },
        )
    if path == "/api/v1/institutions/search":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": [
                    {
                        "id": "AUA-KE-000001",
                        "slug": "university-of-nairobi-ke",
                        "name": "University of Nairobi",
                        "abbreviation": "UoN",
                        "country": {"code": "KE", "name": "Kenya", "subregion": "Eastern Africa"},
                        "institution_type": "university",
                        "ownership": "public",
                        "verification_status": "partially_verified",
                    }
                ],
                "pagination": {"page": 1, "page_size": 10, "total": 1, "total_pages": 1},
            },
        )
    if path == "/api/v1/domains/lookup":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "query_domain": "students.uonbi.ac.ke",
                    "matched": True,
                    "match_type": "parent_domain",
                    "matched_domain": "uonbi.ac.ke",
                    "verification_status": "unverified",
                    "disclaimer": "Does not verify individual student affiliation.",
                    "institution": {
                        "id": "AUA-KE-000001",
                        "slug": "university-of-nairobi-ke",
                        "name": "University of Nairobi",
                        "country": {"code": "KE", "name": "Kenya"},
                        "institution_type": "university",
                        "ownership": "public",
                    },
                },
            },
        )
    if path == "/api/v1/stats/countries":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "countries_in_scope": 54,
                    "countries_with_published_data": 7,
                    "by_coverage_status": {"published": 1, "partial": 6, "source_mapped": 33},
                    "by_subregion": {"Eastern Africa": 73},
                },
            },
        )
    if path == "/api/v1/geo/nearby":
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": [
                    {
                        "institution_id": "AUA-UG-000028",
                        "institution_name": "Makerere University",
                        "campus_name": "Main Campus",
                        "city": "Kampala",
                        "country": "UG",
                        "latitude": 0.335,
                        "longitude": 32.568,
                        "distance_km": 0.4,
                    }
                ],
            },
        )
    if path == "/api/v1/export/countries/UG":
        return httpx.Response(
            200,
            json={"dataset_version": "1.0.0", "count": 47, "data": []},
            headers={
                "X-Dataset-Version": "1.0.0",
                "X-Generated-At": "2026-11-29T00:00:00Z",
                "X-Data-Attribution": "CC BY 4.0",
            },
        )
    if path == "/api/v1/institutions/missing":
        return httpx.Response(
            404,
            json={"status": "error", "code": 404, "message": "Institution not found."},
        )
    if path == "/api/v1/institutions/unauthorized":
        return httpx.Response(403, json={"status": "error", "code": 403, "message": "Forbidden"})
    if path == "/api/v1/institutions/ratelimited":
        return httpx.Response(
            429,
            headers={"Retry-After": "12"},
            json={"status": "error", "code": 429, "message": "Too many requests"},
        )
    return httpx.Response(404, json={"status": "error", "code": 404, "message": "Not found"})


def test_sync_client_endpoints_and_error_handling():
    secret = "super-secret-admin-token-999"
    transport = httpx.MockTransport(_mock_handler)
    with AfricanUniversitiesClient(
        base_url="https://api.example.org",
        admin_token=secret,
        transport=transport,
    ) as client:
        assert secret not in repr(client)

        page = client.list_institutions(country="UG")
        assert len(page.data) == 1
        assert page.data[0].id == "AUA-UG-000028"

        search = client.search_institutions("nairobi", country="KE")
        assert search.data[0].id == "AUA-KE-000001"

        lookup = client.lookup_domain("students.uonbi.ac.ke")
        assert lookup.matched is True
        assert lookup.match_type == "parent_domain"
        assert lookup.institution is not None
        assert lookup.institution.country.code == "KE"

        nearby = client.geo_nearby(0.335, 32.568, radius_km=10)
        assert nearby[0].distance_km == 0.4

        exported = client.export_country("UG", fmt="json")
        assert exported.dataset_version == "1.0.0"
        assert exported.parsed_json is not None
        assert exported.parsed_json["count"] == 47

        with pytest.raises(NotFoundError):
            client.get_institution("missing")

        with pytest.raises(AuthenticationError) as auth_exc:
            client.get_institution("unauthorized")
        assert secret not in str(auth_exc.value)

        with pytest.raises(RateLimitError) as rl_exc:
            client.get_institution("ratelimited")
        assert rl_exc.value.retry_after == 12


@pytest.mark.asyncio
async def test_async_client_queries_and_stats():
    transport = httpx.MockTransport(_mock_handler)
    async with AsyncAfricanUniversitiesClient(
        base_url="https://api.example.org",
        transport=transport,
    ) as client:
        stats = await client.get_country_coverage_stats()
        assert stats.countries_in_scope == 54
        assert stats.countries_with_published_data == 7

        lookup = await client.lookup_domain("students.uonbi.ac.ke")
        assert lookup.matched is True
