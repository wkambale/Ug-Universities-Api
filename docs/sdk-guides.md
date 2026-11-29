# SDK guides

You can consume African Universities API directly with `httpx`, `fetch`, or `curl`, or use the official client SDKs maintained under `sdks/`.

## Python (`sdks/python/`)

The Python SDK provides synchronous and asynchronous typed clients built on `httpx` and Pydantic v2 models covering institutions, countries, domain lookup, accreditation, geographic search, statistics, and bulk exports.

### Direct `httpx` client pattern

```python
import httpx


def search_african_universities(query: str, country: str | None = None) -> list[dict]:
    params: dict[str, str | int] = {"q": query, "page_size": 10}
    if country:
        params["country"] = country
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
        response = client.get("/api/v1/institutions/search", params=params)
        response.raise_for_status()
        return response.json()["data"]
```

### Async `httpx` pattern

```python
import asyncio
import httpx


async def get_coverage_summary() -> dict:
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
        countries_res, institutions_res = await asyncio.gather(
            client.get("/api/v1/stats/countries"),
            client.get("/api/v1/stats/institutions"),
        )
        countries_res.raise_for_status()
        institutions_res.raise_for_status()
        return {
            "countries": countries_res.json()["data"],
            "institutions": institutions_res.json()["data"],
        }
```

## JavaScript and TypeScript (`sdks/javascript/`)

The TypeScript SDK wraps the standard `fetch` API with zero runtime dependencies and strict TypeScript types for Node 18+ and browsers.

### Direct `fetch` helper pattern

```javascript
export async function lookupUniversityDomain(baseUrl, domain) {
  const params = new URLSearchParams({ domain });
  const response = await fetch(`${baseUrl}/api/v1/domains/lookup?${params.toString()}`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Domain lookup failed with HTTP ${response.status}`);
  }
  const payload = await response.json();
  return payload.data;
}
```

## Standalone example applications

See `examples/` for isolated runnable reference apps covering:

- University search
- Institutional email domain lookup
- Campus map visualization
- Country-level coverage statistics
- Scholarship institution selector
