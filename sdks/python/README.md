# African Universities API Python SDK

Typed synchronous and asynchronous Python client library built on `httpx` and Pydantic v2 for consuming the African Universities API (`/api/v1/`).

## Installation (local editable mode)

```bash
pip install -e sdks/python
```

## Synchronous usage

```python
from african_universities import AfricanUniversitiesClient

with AfricanUniversitiesClient(base_url="http://127.0.0.1:8000") as client:
    page = client.list_institutions(country="UG", ownership="public", page_size=5)
    for inst in page.data:
        print(inst.id, inst.name)

    lookup = client.lookup_domain("students.uonbi.ac.ke")
    print(lookup.matched, lookup.match_type, lookup.disclaimer)
```

## Asynchronous usage

```python
import asyncio
from african_universities import AsyncAfricanUniversitiesClient


async def main() -> None:
    async with AsyncAfricanUniversitiesClient(base_url="http://127.0.0.1:8000") as client:
        stats = await client.get_country_coverage_stats()
        print("Countries in scope:", stats.countries_in_scope)


asyncio.run(main())
```

## Running tests

```bash
PYTHONPATH=sdks/python pytest sdks/python/tests/ -v
```
