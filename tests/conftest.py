import os
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

_TEST_DB_URL = os.environ.get("TEST_DATABASE_URL", "sqlite+aiosqlite:///:memory:")

# Set environment variables before importing app modules
os.environ["DATABASE_URL"] = _TEST_DB_URL
os.environ["ADMIN_TOKEN"] = "test-token"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["ENVIRONMENT"] = "testing"

from app.core.security import rate_limiter  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

_engine_kwargs: dict[str, Any] = {"echo": False}
if not _TEST_DB_URL.startswith("sqlite"):
    _engine_kwargs["poolclass"] = NullPool

engine_test = create_async_engine(_TEST_DB_URL, **_engine_kwargs)
AsyncSessionLocalTest = async_sessionmaker(engine_test, expire_on_commit=False)


async def override_get_db():
    async with AsyncSessionLocalTest() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
async def create_tables():
    rate_limiter.reset()
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    rate_limiter.reset()
    async with engine_test.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db_session():
    async with AsyncSessionLocalTest() as session:
        yield session


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


@pytest.fixture
def admin_headers():
    return {"Authorization": "Bearer test-token"}
