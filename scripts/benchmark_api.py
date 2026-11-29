from __future__ import annotations

import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@dataclass(frozen=True)
class EndpointBenchmark:
    path: str
    iterations: int
    p50_ms: float
    p95_ms: float
    max_ms: float
    status_code: int


async def run_benchmarks(*, iterations: int = 10) -> list[EndpointBenchmark]:
    """Run in-process ASGI latency benchmarks against a fully ingested SQLite database."""
    os.environ.setdefault("ENVIRONMENT", "development")
    os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
    os.environ.setdefault("ADMIN_TOKEN", "benchmark-admin-token-at-least-24-chars")
    os.environ.setdefault("SECRET_KEY", "benchmark-secret-key-at-least-24-chars")

    from app.database import Base, get_db
    from app.ingestion.pipeline import sync_all_data_packs_to_db
    from app.main import app

    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "bench.db"
        engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
        session_factory = async_sessionmaker(engine, expire_on_commit=False)

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with session_factory() as db:
            await sync_all_data_packs_to_db(db, PROJECT_ROOT / "data")

        async def override_get_db():
            async with session_factory() as session:
                yield session

        previous = app.dependency_overrides.get(get_db)
        app.dependency_overrides[get_db] = override_get_db
        results: list[EndpointBenchmark] = []
        endpoints = (
            "/api/v1/institutions?page=1&page_size=20",
            "/api/v1/institutions/search?q=makerere",
            "/api/v1/domains/lookup?domain=students.uonbi.ac.ke",
            "/api/v1/geo/nearby?lat=0.335&lng=32.568&radius_km=25",
            "/api/v1/stats/countries",
            "/api/v1/export/json?country=UG",
        )
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://benchmark") as client:
                for path in endpoints:
                    timings: list[float] = []
                    last_status = 200
                    for _ in range(iterations):
                        t0 = time.perf_counter()
                        res = await client.get(path)
                        elapsed_ms = (time.perf_counter() - t0) * 1000.0
                        last_status = res.status_code
                        timings.append(elapsed_ms)
                    timings.sort()
                    p95_idx = min(len(timings) - 1, int(round(0.95 * (len(timings) - 1))))
                    results.append(
                        EndpointBenchmark(
                            path=path,
                            iterations=iterations,
                            p50_ms=round(statistics.median(timings), 2),
                            p95_ms=round(timings[p95_idx], 2),
                            max_ms=round(max(timings), 2),
                            status_code=last_status,
                        )
                    )
        finally:
            if previous is None:
                app.dependency_overrides.pop(get_db, None)
            else:
                app.dependency_overrides[get_db] = previous
            await engine.dispose()

        return results


def main() -> int:
    benchmarks = asyncio.run(run_benchmarks(iterations=10))
    print(json.dumps([b.__dict__ for b in benchmarks], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
