from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from alembic import command
from app.database import Base, build_engine_args
from app.universities.models import University
from app.universities.schemas import UniversityCreate
from scripts.seed import DEFAULT_JSON_PATH, seed

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_build_engine_args_configures_postgresql_pool():
    """PostgreSQL engines enable pool_pre_ping and pool_recycle; SQLite omits pool kwargs."""
    pg_args = build_engine_args("postgresql+asyncpg://u:p@localhost:5432/db")
    assert pg_args["pool_pre_ping"] is True
    assert pg_args["pool_recycle"] == 1800
    assert pg_args["pool_size"] == 5
    assert pg_args["max_overflow"] == 10

    sqlite_args = build_engine_args("sqlite+aiosqlite:///:memory:")
    assert sqlite_args == {"echo": False}


def test_alembic_upgrade_and_downgrade_round_trip(tmp_path: Path):
    """Alembic migrations cleanly create and tear down the universities table and indexes."""
    db_file = tmp_path / "alembic_test.db"
    alembic_cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite+aiosqlite:///{db_file}")

    command.upgrade(alembic_cfg, "head")

    with sqlite3.connect(db_file) as conn:
        tables = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        expected_tables = {
            "universities",
            "countries",
            "sources",
            "regulatory_authorities",
            "institutions",
            "campuses",
            "domains",
            "accreditation_records",
            "institution_sources",
            "institution_identifiers",
            "institution_mergers",
            "change_logs",
            "alembic_version",
        }
        assert expected_tables.issubset(tables)

        indexes = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='universities'"
            )
        }
        assert {
            "ix_universities_id",
            "ix_universities_name",
            "ix_universities_location",
            "ix_universities_type",
            "ix_universities_is_active",
        }.issubset(indexes)

    command.downgrade(alembic_cfg, "base")

    with sqlite3.connect(db_file) as conn:
        tables_after = {
            row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "universities" not in tables_after
        assert "institutions" not in tables_after
        assert "countries" not in tables_after


@pytest.mark.asyncio
async def test_seed_is_idempotent_and_preserves_zero_coordinates(tmp_path: Path):
    """Running seed twice upserts without duplicates and preserves valid 0.0 coordinates."""
    db_file = tmp_path / "seed_test.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    inserted1, updated1 = await seed(session_factory=session_factory)
    assert inserted1 == 47
    assert updated1 == 0

    inserted2, updated2 = await seed(session_factory=session_factory)
    assert inserted2 == 0
    assert updated2 == 47

    async with session_factory() as db:
        count = (await db.execute(select(func.count(University.id)))).scalar()
        assert count == 47

    # Equator coordinate regression check: latitude 0.0 and longitude 0.0 must not become None
    equator_json = tmp_path / "equator.json"
    equator_json.write_text(
        json.dumps(
            [
                {
                    "name": "Equator Test University",
                    "abbrev": "ETU",
                    "location": "Kayabwe",
                    "type": "private",
                    "domains": ["etu.ac.ug"],
                    "web_pages": ["https://etu.ac.ug/"],
                    "latitude": 0.0,
                    "longitude": 0.0,
                    "established": 2020,
                }
            ]
        ),
        encoding="utf-8",
    )
    ins_eq, upd_eq = await seed(session_factory=session_factory, json_path=equator_json)
    assert (ins_eq, upd_eq) == (1, 0)

    async with session_factory() as db:
        row = (
            await db.execute(select(University).where(University.name == "Equator Test University"))
        ).scalar_one()
        assert row.latitude == 0.0
        assert row.longitude == 0.0

    await engine.dispose()


def test_seed_dataset_all_47_records_are_complete_and_valid():
    """All 47 records in uganda-universities-domains.json pass schema and completeness checks."""
    records = json.loads(DEFAULT_JSON_PATH.read_text(encoding="utf-8"))
    assert len(records) == 47

    names: set[str] = set()
    for entry in records:
        validated = UniversityCreate.model_validate(entry)
        assert validated.name not in names, f"Duplicate university name: {validated.name}"
        names.add(validated.name)
        assert validated.abbrev, f"Missing abbrev for {validated.name}"
        assert validated.latitude is not None and -2.0 <= validated.latitude <= 5.0
        assert validated.longitude is not None and 29.0 <= validated.longitude <= 36.0
        assert entry.get("country") == "Uganda"
        assert entry.get("alpha_two_code") == "UG"
        assert entry.get("alpha_three_code") == "UGA"
