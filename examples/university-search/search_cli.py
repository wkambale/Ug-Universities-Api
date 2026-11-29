from __future__ import annotations

import os
import sys

import httpx


def search_institutions(query: str, country: str | None = None, base_url: str | None = None) -> int:
    url = (base_url or os.environ.get("AUA_BASE_URL", "http://127.0.0.1:8000")).rstrip("/")
    params: dict[str, str | int] = {"q": query, "page_size": 15}
    if country:
        params["country"] = country.upper()

    with httpx.Client(base_url=url, timeout=10.0) as client:
        response = client.get("/api/v1/institutions/search", params=params)
        response.raise_for_status()
        items = response.json().get("data", [])

    if not items:
        print(f"No institutions matched query {query!r}.")
        return 0

    for item in items:
        country_code = item.get("country", {}).get("code", "")
        print(
            f"{item['id']} | {item['name']} ({country_code}) | "
            f"{item['ownership']} | {item['verification_status']}"
        )
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python examples/university-search/search_cli.py <query> [country_code]")
        return 1
    query = sys.argv[1]
    country = sys.argv[2] if len(sys.argv) > 2 else None
    return search_institutions(query, country=country)


if __name__ == "__main__":
    raise SystemExit(main())
