from __future__ import annotations

import os
import sys

import httpx


def lookup_email_domain(raw_input: str, base_url: str | None = None) -> int:
    domain = raw_input.strip().rsplit("@", maxsplit=1)[-1]
    url = (base_url or os.environ.get("AUA_BASE_URL", "http://127.0.0.1:8000")).rstrip("/")

    with httpx.Client(base_url=url, timeout=10.0) as client:
        response = client.get("/api/v1/domains/lookup", params={"domain": domain})
        response.raise_for_status()
        data = response.json()["data"]

    if data["matched"] and data.get("institution"):
        inst = data["institution"]
        print(f"Matched ({data['match_type']}): {inst['name']} [{inst['id']}]")
        print(f"Country: {inst['country']['name']} ({inst['country']['code']})")
        print(f"Domain verification status: {data['verification_status']}")
    else:
        print(f"Unmatched domain: {data['query_domain']} (not evidence of fraud)")
    print(f"Notice: {data['disclaimer']}")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python examples/email-domain-lookup/verify_domain.py <email_or_domain>")
        return 1
    return lookup_email_domain(sys.argv[1])


if __name__ == "__main__":
    raise SystemExit(main())
