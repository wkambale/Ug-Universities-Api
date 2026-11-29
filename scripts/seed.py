"""
Idempotent database seed script for African Universities API (Uganda baseline dataset).
Run after applying Alembic migrations:
    python scripts/seed.py
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.catalog.compat import seed_all_countries, sync_university_to_canonical  # noqa: E402
from app.database import AsyncSessionLocal  # noqa: E402
from app.universities.models import University  # noqa: E402
from app.universities.schemas import UniversityCreate  # noqa: E402

DEFAULT_JSON_PATH = PROJECT_ROOT / "uganda-universities-domains.json"


def _resolve_coordinate(entry: dict[str, Any], primary_key: str, legacy_key: str) -> float | None:
    """Resolve a coordinate field without treating valid 0.0 values as missing."""
    value = entry.get(primary_key)
    if value is not None and value != "":
        return float(value)
    legacy_value = entry.get(legacy_key)
    if legacy_value is not None and legacy_value != "":
        return float(legacy_value)
    return None


def _normalize_seed_entry(entry: dict[str, Any]) -> tuple[UniversityCreate, str, str, str]:
    payload = UniversityCreate.model_validate(
        {
            "name": entry.get("name") or entry.get("uni_name"),
            "abbrev": entry.get("abbrev"),
            "location": entry.get("location") or entry.get("main_loc"),
            "type": entry.get("type", "private"),
            "domains": entry.get("domains") or [],
            "web_pages": entry.get("web_pages") or [],
            "latitude": _resolve_coordinate(entry, "latitude", "lat"),
            "longitude": _resolve_coordinate(entry, "longitude", "lon"),
            "established": entry.get("established"),
            "logo_url": entry.get("logo_url"),
        }
    )
    alpha_two = str(entry.get("alpha_two_code") or "UG")
    alpha_three = str(entry.get("alpha_three_code") or "UGA")
    country = str(entry.get("country") or "Uganda")
    return payload, alpha_two, alpha_three, country


async def seed(
    *,
    session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal,
    json_path: Path = DEFAULT_JSON_PATH,
) -> tuple[int, int]:
    """Upsert university records from JSON into the database. Returns (inserted, updated)."""
    with json_path.open(encoding="utf-8") as handle:
        records: list[dict[str, Any]] = json.load(handle)

    inserted = 0
    updated = 0

    async with session_factory() as db:
        await seed_all_countries(db)
        for entry in records:
            validated, alpha_two, alpha_three, country = _normalize_seed_entry(entry)
            result = await db.execute(select(University).where(University.name == validated.name))
            existing = result.scalar_one_or_none()
            values = validated.model_dump()

            if existing is None:
                uni = University(
                    **values,
                    alpha_two_code=alpha_two,
                    alpha_three_code=alpha_three,
                    country=country,
                )
                db.add(uni)
                await db.flush()
                await sync_university_to_canonical(db, uni, actor="seed_script")
                inserted += 1
            else:
                for key, value in values.items():
                    setattr(existing, key, value)
                existing.alpha_two_code = alpha_two
                existing.alpha_three_code = alpha_three
                existing.country = country
                await db.flush()
                await sync_university_to_canonical(db, existing, actor="seed_script")
                updated += 1

        await db.commit()

    print(f"Seed complete: {inserted} inserted, {updated} updated.")
    return inserted, updated


if __name__ == "__main__":
    asyncio.run(seed())
