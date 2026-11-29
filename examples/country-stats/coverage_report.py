from __future__ import annotations

import os

import httpx


def print_coverage_report(base_url: str | None = None) -> int:
    url = (base_url or os.environ.get("AUA_BASE_URL", "http://127.0.0.1:8000")).rstrip("/")
    with httpx.Client(base_url=url, timeout=10.0) as client:
        countries = client.get("/api/v1/stats/countries").json()["data"]
        institutions = client.get("/api/v1/stats/institutions").json()["data"]

    print(f"African countries in scope: {countries['countries_in_scope']}")
    print(f"Countries with published or partial data: {countries['countries_with_published_data']}")
    print(f"Coverage breakdown: {countries['by_coverage_status']}")
    print(f"Total active institutions: {institutions['active_institutions']}")
    print(f"Verification breakdown: {institutions['by_verification_status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(print_coverage_report())
