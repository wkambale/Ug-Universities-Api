from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.database import get_db
from app.main import app


def test_settings_repr_and_str_redact_secrets():
    """Settings repr and str must never expose DATABASE_URL, ADMIN_TOKEN, or SECRET_KEY."""
    cfg = Settings(
        DATABASE_URL="postgresql+asyncpg://api_user:super_secret_pw@db.internal:5432/universities",
        ADMIN_TOKEN="admin_secret_token_value_1234567890",
        SECRET_KEY="app_signing_secret_value_1234567890",
        ENVIRONMENT="production",
        CORS_ORIGINS="https://uniapi.aiforuganda.org, https://aiforuganda.org",
    )
    for rendered in (repr(cfg), str(cfg)):
        assert "super_secret_pw" not in rendered
        assert "admin_secret_token_value_1234567890" not in rendered
        assert "app_signing_secret_value_1234567890" not in rendered
        assert "DATABASE_URL=<redacted>" in rendered
        assert "ADMIN_TOKEN=<redacted>" in rendered
        assert "SECRET_KEY=<redacted>" in rendered
    assert cfg.cors_origins_list == [
        "https://uniapi.aiforuganda.org",
        "https://aiforuganda.org",
    ]


def test_settings_rejects_weak_production_secrets_and_invalid_env():
    """Production mode rejects placeholder or short secrets and invalid environments."""
    with pytest.raises(ValidationError, match="at least 24 characters"):
        Settings(
            DATABASE_URL="postgresql+asyncpg://u:p@localhost:5432/db",
            ADMIN_TOKEN="local-dev-token-change-me",
            SECRET_KEY="a" * 32,
            ENVIRONMENT="production",
        )

    with pytest.raises(ValidationError, match="at least 24 characters"):
        Settings(
            DATABASE_URL="postgresql+asyncpg://u:p@localhost:5432/db",
            ADMIN_TOKEN="short",
            SECRET_KEY="a" * 32,
            ENVIRONMENT="production",
        )

    with pytest.raises(ValidationError, match="must not be empty"):
        Settings(
            DATABASE_URL="sqlite+aiosqlite:///:memory:",
            ADMIN_TOKEN="   ",
            SECRET_KEY="valid-secret",
            ENVIRONMENT="development",
        )

    with pytest.raises(ValidationError, match="ENVIRONMENT"):
        Settings(
            DATABASE_URL="sqlite+aiosqlite:///:memory:",
            ADMIN_TOKEN="dev-token",
            SECRET_KEY="dev-secret",
            ENVIRONMENT="invalid-env",
        )

    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings(
            DATABASE_URL="mysql://user:pass@localhost/db",
            ADMIN_TOKEN="dev-token",
            SECRET_KEY="dev-secret",
            ENVIRONMENT="development",
        )


@pytest.mark.asyncio
async def test_readiness_hides_raw_database_exception_details(client):
    """GET /ready must not leak connection strings or driver tracebacks on failure."""

    class _FailingSession:
        async def execute(self, _stmt):
            raise RuntimeError(
                "connection failed: postgresql+asyncpg://api_user:TOPSECRET@/cloudsql/proj:reg:db"
            )

    async def _failing_db():
        yield _FailingSession()

    original = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = _failing_db
    try:
        res = await client.get("/ready")
    finally:
        app.dependency_overrides[get_db] = original

    assert res.status_code == 503
    body = res.json()
    assert body["status"] == "error"
    assert body["message"] == "Database unavailable."
    assert "TOPSECRET" not in res.text
    assert "/cloudsql/" not in res.text


@pytest.mark.asyncio
async def test_security_headers_csp_and_write_no_store(client, admin_headers, monkeypatch):
    """JSON routes set strict CSP, docs routes allow Swagger UI, and writes set Cache-Control."""
    import app.main as main_mod

    res_api = await client.get("/api/v1/universities/types")
    assert res_api.headers["X-Content-Type-Options"] == "nosniff"
    assert res_api.headers["X-Frame-Options"] == "DENY"
    assert "default-src 'none'" in res_api.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in res_api.headers["Content-Security-Policy"]

    res_docs = await client.get("/docs")
    assert "frame-ancestors 'none'" in res_docs.headers["Content-Security-Policy"]
    assert "script-src" in res_docs.headers["Content-Security-Policy"]

    res_write = await client.post(
        "/api/v1/universities/",
        json={
            "name": "Header Test Uni",
            "location": "Kampala",
            "type": "public",
            "domains": ["htu.ac.ug"],
            "web_pages": ["https://htu.ac.ug"],
        },
        headers=admin_headers,
    )
    assert res_write.status_code == 201
    assert res_write.headers["Cache-Control"] == "no-store"

    monkeypatch.setattr(main_mod.settings, "ENVIRONMENT", "production")
    res_prod = await client.get("/health")
    assert "Strict-Transport-Security" in res_prod.headers
