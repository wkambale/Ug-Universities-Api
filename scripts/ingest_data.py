"""Idempotently ingest all African countries, source registers, and country data packs.

Usage:
    python scripts/ingest_data.py
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database import AsyncSessionLocal  # noqa: E402
from app.ingestion.pipeline import sync_all_data_packs_to_db  # noqa: E402


async def run_ingestion() -> None:
    async with AsyncSessionLocal() as db:
        report = await sync_all_data_packs_to_db(db, PROJECT_ROOT / "data")
    print(
        f"Ingestion complete: countries={report.countries_seeded}, "
        f"authorities={report.authorities_synced}, sources={report.sources_synced}, "
        f"inserted={report.institutions_inserted}, updated={report.institutions_updated}, "
        f"campuses={report.campuses_synced}, domains={report.domains_synced}, "
        f"accreditations={report.accreditations_synced}, "
        f"duplicate_warnings={report.duplicate_warnings}."
    )


if __name__ == "__main__":
    asyncio.run(run_ingestion())
