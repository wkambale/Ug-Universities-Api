from __future__ import annotations

import hashlib
import logging
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.catalog.models import Country, Institution
from app.database import Base
from app.ingestion.pipeline import sync_all_data_packs_to_db
from scripts.benchmark_api import run_benchmarks

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT / "data"


@pytest.mark.asyncio
async def test_etag_conditional_caching_304_and_invalidation_on_update(
    client, db_session, admin_headers
):
    """Public /api/v1/ GET routes emit ETag and Cache-Control, honor If-None-Match 304, and invalidate on write."""
    await sync_all_data_packs_to_db(db_session, DATA_ROOT)

    first = await client.get("/api/v1/institutions/AUA-UG-000028")
    assert first.status_code == 200
    etag_v1 = first.headers.get("etag")
    assert etag_v1 is not None and etag_v1.startswith('W/"')
    assert "public" in first.headers.get("cache-control", "")
    assert "max-age=" in first.headers.get("cache-control", "")
    assert "Accept" in first.headers.get("vary", "")

    # Matching If-None-Match returns 304 with empty body
    cached = await client.get(
        "/api/v1/institutions/AUA-UG-000028",
        headers={"If-None-Match": etag_v1},
    )
    assert cached.status_code == 304
    assert cached.content == b""
    assert cached.headers.get("etag") == etag_v1
    assert cached.headers.get("x-content-type-options") == "nosniff"

    # Also test weak-stripped comparison (without W/ prefix)
    strong_form = etag_v1.removeprefix("W/")
    cached_strong = await client.get(
        "/api/v1/institutions/AUA-UG-000028",
        headers={"If-None-Match": strong_form},
    )
    assert cached_strong.status_code == 304

    # Mutate institution via admin PATCH -> ETag must change and return 200
    patch_res = await client.patch(
        "/api/v1/institutions/AUA-UG-000028",
        headers=admin_headers,
        json={"description": "Updated description for ETag invalidation test."},
    )
    assert patch_res.status_code == 200
    assert patch_res.headers.get("cache-control") == "no-store"

    after_update = await client.get(
        "/api/v1/institutions/AUA-UG-000028",
        headers={"If-None-Match": etag_v1},
    )
    assert after_update.status_code == 200
    etag_v2 = after_update.headers.get("etag")
    assert etag_v2 is not None and etag_v2 != etag_v1

    # Health probes never return public Cache-Control or ETag
    health = await client.get("/health")
    assert health.status_code == 200
    assert "etag" not in health.headers
    assert "public" not in health.headers.get("cache-control", "")


@pytest.mark.asyncio
async def test_admin_audit_logging_records_outcomes_without_leaking_token(
    client, db_session, admin_headers, caplog
):
    """Admin authentication logs granted and denied audit events without exposing bearer tokens."""
    await sync_all_data_packs_to_db(db_session, DATA_ROOT)
    bad_secret = "wrong-token-value-must-never-appear-in-logs"
    good_secret = admin_headers["Authorization"].split(" ", 1)[1]

    with caplog.at_level(logging.INFO, logger="african_universities.audit"):
        denied = await client.patch(
            "/api/v1/institutions/AUA-UG-000028",
            headers={"Authorization": f"Bearer {bad_secret}"},
            json={"abbreviation": "MAK"},
        )
        assert denied.status_code == 403

        granted = await client.patch(
            "/api/v1/institutions/AUA-UG-000028",
            headers=admin_headers,
            json={"abbreviation": "MAK"},
        )
        assert granted.status_code == 200

    messages = [record.getMessage() for record in caplog.records]
    assert any("admin_auth_denied" in msg for msg in messages)
    assert any("admin_auth_granted" in msg for msg in messages)
    combined = "\n".join(messages)
    assert bad_secret not in combined
    assert good_secret not in combined


def test_canonical_schema_indexes_cover_filter_search_and_geo_columns():
    """Verify SQLAlchemy metadata defines indexes on critical query, search, domain, and geo columns."""

    def indexed_columns(table_name: str) -> set[str]:
        table = Base.metadata.tables[table_name]
        cols: set[str] = set()
        for idx in table.indexes:
            cols.update(col.name for col in idx.columns)
        return cols

    assert {"alpha2", "subregion", "coverage_status"} <= indexed_columns("countries")
    assert {
        "aua_id",
        "slug",
        "name_normalized",
        "country_id",
        "institution_type",
        "ownership",
        "verification_status",
        "is_active",
    } <= indexed_columns("institutions")
    assert {"institution_id", "city_normalized", "latitude", "longitude"} <= indexed_columns(
        "campuses"
    )
    assert {"institution_id", "domain", "verification_status", "is_primary"} <= indexed_columns(
        "domains"
    )
    assert {"institution_id", "authority_id", "status"} <= indexed_columns("accreditation_records")
    assert {"entity_type", "entity_id", "changed_at", "is_public"} <= indexed_columns("change_logs")


@pytest.mark.asyncio
async def test_backup_and_restore_roundtrip_and_shell_script_syntax(tmp_path: Path):
    """Backup/restore scripts pass bash syntax validation and SQLite backup/restore preserves dataset fidelity."""
    for script_name in ("backup_db.sh", "restore_db.sh"):
        script_path = PROJECT_ROOT / "scripts" / script_name
        assert script_path.is_file()
        result = subprocess.run(  # noqa: S603
            ["bash", "-n", str(script_path)],  # noqa: S607
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"Syntax error in {script_name}: {result.stderr}"

    # Verify full backup + SHA-256 checksum + wipe + restore round-trip
    live_db = tmp_path / "live.db"
    backup_db = tmp_path / "backup.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{live_db}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with session_factory() as db:
        report = await sync_all_data_packs_to_db(db, DATA_ROOT)
        expected_institutions = report.institutions_inserted
        assert expected_institutions >= 73

    await engine.dispose()

    # Create consistent backup via SQLite online backup API and checksum it
    with sqlite3.connect(live_db) as src, sqlite3.connect(backup_db) as dst:
        src.backup(dst)
    expected_sha = hashlib.sha256(backup_db.read_bytes()).hexdigest()

    # Simulate total database loss
    live_db.unlink()
    assert not live_db.exists()

    # Verify checksum and restore
    assert hashlib.sha256(backup_db.read_bytes()).hexdigest() == expected_sha
    shutil.copy2(backup_db, live_db)

    restored_engine = create_async_engine(f"sqlite+aiosqlite:///{live_db}")
    restored_factory = async_sessionmaker(restored_engine, expire_on_commit=False)
    async with restored_factory() as db:
        country_count = (await db.execute(select(func.count(Country.id)))).scalar_one()
        inst_count = (await db.execute(select(func.count(Institution.id)))).scalar_one()
        assert country_count == 54
        assert inst_count == expected_institutions
    await restored_engine.dispose()


@pytest.mark.asyncio
async def test_api_benchmark_smoke_run_meets_latency_budget():
    """In-process pagination, search, lookup, geo, stats, and export benchmarks complete cleanly."""
    results = await run_benchmarks(iterations=3)
    assert len(results) == 6
    for bench in results:
        assert bench.status_code == 200, f"Benchmark failed on {bench.path}: {bench.status_code}"
        assert bench.p95_ms < 2000.0, f"Unexpectedly slow p95 on {bench.path}: {bench.p95_ms} ms"
