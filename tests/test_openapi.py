import pytest


@pytest.mark.asyncio
async def test_openapi_publishes_typed_response_and_error_schemas(client):
    """OpenAPI schema defines concrete response and error models for every endpoint."""
    res = await client.get("/openapi.json")
    assert res.status_code == 200
    spec = res.json()

    schemas = spec["components"]["schemas"]
    expected_schemas = {
        "UniversityOut",
        "UniversityGeo",
        "UniversityCreate",
        "UniversityUpdate",
        "UniversityResponse",
        "UniversityDataListResponse",
        "UniversityListResponse",
        "UniversityGeoListResponse",
        "StringListResponse",
        "CountByTypeResponse",
        "MessageResponse",
        "StatsData",
        "StatsResponse",
        "HealthResponse",
        "ReadinessResponse",
        "RootResponse",
        "ErrorResponse",
    }
    missing = expected_schemas - set(schemas.keys())
    assert not missing, f"Missing OpenAPI schemas: {sorted(missing)}"

    paths = spec["paths"]

    def ref_for(path: str, method: str, code: str) -> str:
        content = paths[path][method]["responses"][code]["content"]
        return str(content["application/json"]["schema"]["$ref"])

    assert ref_for("/", "get", "200") == "#/components/schemas/RootResponse"
    assert ref_for("/health", "get", "200") == "#/components/schemas/HealthResponse"
    assert ref_for("/ready", "get", "200") == "#/components/schemas/ReadinessResponse"
    assert ref_for("/ready", "get", "503") == "#/components/schemas/ErrorResponse"
    assert ref_for("/api/v1/stats/", "get", "200") == "#/components/schemas/StatsResponse"
    assert (
        ref_for("/api/v1/universities/", "get", "200")
        == "#/components/schemas/UniversityListResponse"
    )
    assert (
        ref_for("/api/v1/universities/geo", "get", "200")
        == "#/components/schemas/UniversityGeoListResponse"
    )
    assert (
        ref_for("/api/v1/universities/domains", "get", "200")
        == "#/components/schemas/StringListResponse"
    )
    assert (
        ref_for("/api/v1/universities/locations", "get", "200")
        == "#/components/schemas/StringListResponse"
    )
    assert (
        ref_for("/api/v1/universities/types", "get", "200")
        == "#/components/schemas/StringListResponse"
    )
    assert (
        ref_for("/api/v1/universities/count", "get", "200")
        == "#/components/schemas/CountByTypeResponse"
    )
    assert (
        ref_for("/api/v1/universities/export/json", "get", "200")
        == "#/components/schemas/UniversityDataListResponse"
    )
    assert (
        "text/csv" in paths["/api/v1/universities/export/csv"]["get"]["responses"]["200"]["content"]
    )
    assert (
        ref_for("/api/v1/universities/{id}", "get", "200")
        == "#/components/schemas/UniversityResponse"
    )
    assert (
        ref_for("/api/v1/universities/{id}", "get", "404") == "#/components/schemas/ErrorResponse"
    )
    assert (
        ref_for("/api/v1/universities/", "post", "201") == "#/components/schemas/UniversityResponse"
    )
    assert ref_for("/api/v1/universities/", "post", "409") == "#/components/schemas/ErrorResponse"
    assert (
        ref_for("/api/v1/universities/{id}", "put", "200")
        == "#/components/schemas/UniversityResponse"
    )
    assert (
        ref_for("/api/v1/universities/{id}", "put", "409") == "#/components/schemas/ErrorResponse"
    )
    assert (
        ref_for("/api/v1/universities/{id}", "patch", "200")
        == "#/components/schemas/UniversityResponse"
    )
    assert (
        ref_for("/api/v1/universities/{id}", "delete", "200")
        == "#/components/schemas/MessageResponse"
    )

    # PUT must reference UniversityCreate (full replacement), PATCH must reference UniversityUpdate
    put_body_ref = paths["/api/v1/universities/{id}"]["put"]["requestBody"]["content"][
        "application/json"
    ]["schema"]["$ref"]
    patch_body_ref = paths["/api/v1/universities/{id}"]["patch"]["requestBody"]["content"][
        "application/json"
    ]["schema"]["$ref"]
    assert put_body_ref == "#/components/schemas/UniversityCreate"
    assert patch_body_ref == "#/components/schemas/UniversityUpdate"


@pytest.mark.asyncio
async def test_swagger_and_redoc_render_successfully(client):
    """Interactive API docs routes respond with 200 HTML."""
    for path in ("/docs", "/redoc"):
        res = await client.get(path)
        assert res.status_code == 200
        assert "text/html" in res.headers.get("content-type", "")
