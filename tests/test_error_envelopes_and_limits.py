from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_uniform_error_envelope_for_404_405_and_422(client):
    """Unknown routes (404), bad methods (405), and validation errors (422) use the error envelope."""
    res_404 = await client.get("/api/v1/does-not-exist")
    assert res_404.status_code == 404
    body_404 = res_404.json()
    assert body_404["status"] == "error"
    assert body_404["code"] == 404
    assert body_404["message"]

    res_405 = await client.delete("/health")
    assert res_405.status_code == 405
    body_405 = res_405.json()
    assert body_405["status"] == "error"
    assert body_405["code"] == 405

    res_422 = await client.get("/api/v1/universities/?page=0")
    assert res_422.status_code == 422
    body_422 = res_422.json()
    assert body_422["status"] == "error"
    assert body_422["code"] == 422
    assert body_422["message"] == "Request validation failed."
    assert isinstance(body_422["details"], list)
    assert len(body_422["details"]) >= 1

    res_401 = await client.post("/api/v1/universities/", json={})
    assert res_401.status_code == 401
    assert res_401.json()["status"] == "error"
    assert "Bearer" in res_401.headers.get("WWW-Authenticate", "")


@pytest.mark.asyncio
async def test_request_body_size_limit_enforced_declared_and_streamed(
    client, admin_headers, monkeypatch
):
    """Oversized JSON bodies return 413 in the uniform error envelope."""
    import app.core.security as security_mod

    monkeypatch.setattr(security_mod.settings, "MAX_REQUEST_BODY_BYTES", 1024)

    big_payload = {"name": "A" * 2048, "location": "Kampala", "type": "public"}
    res_declared = await client.post(
        "/api/v1/universities/",
        json=big_payload,
        headers=admin_headers,
    )
    assert res_declared.status_code == 413
    assert res_declared.json()["status"] == "error"
    assert res_declared.json()["code"] == 413

    async def _chunked_body():
        yield b'{"name": "'
        yield b"B" * 1500
        yield b'", "location": "Kampala", "type": "public"}'

    res_streamed = await client.post(
        "/api/v1/universities/",
        content=_chunked_body(),
        headers={**admin_headers, "Content-Type": "application/json"},
    )
    assert res_streamed.status_code == 413
    assert res_streamed.json()["status"] == "error"


@pytest.mark.asyncio
async def test_rate_limits_enforced_on_write_and_export_routes(client, admin_headers, monkeypatch):
    """Exceeding write or export limits returns 429 with Retry-After and uniform envelope."""
    import app.core.security as security_mod

    monkeypatch.setattr(security_mod.settings, "WRITE_RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(security_mod.settings, "EXPORT_RATE_LIMIT_PER_MINUTE", 2)
    security_mod.rate_limiter.reset()

    for idx in range(2):
        res = await client.post(
            "/api/v1/universities/",
            json={"name": f"Rate Uni {idx}", "location": "Kampala", "type": "public"},
            headers=admin_headers,
        )
        assert res.status_code == 201

    res_limited_write = await client.post(
        "/api/v1/universities/",
        json={"name": "Rate Uni 3", "location": "Kampala", "type": "public"},
        headers=admin_headers,
    )
    assert res_limited_write.status_code == 429
    assert res_limited_write.json()["status"] == "error"
    assert res_limited_write.json()["code"] == 429
    assert int(res_limited_write.headers["Retry-After"]) >= 1

    # Export bucket is tracked independently from write bucket
    for _ in range(2):
        exp = await client.get("/api/v1/universities/export/json")
        assert exp.status_code == 200

    res_limited_export = await client.get("/api/v1/universities/export/csv")
    assert res_limited_export.status_code == 429
    assert res_limited_export.json()["status"] == "error"
    assert int(res_limited_export.headers["Retry-After"]) >= 1
