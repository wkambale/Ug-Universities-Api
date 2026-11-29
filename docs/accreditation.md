# Accreditation data

African Universities API models institutional accreditation as first-class records linked to national higher education authorities, preserving original regulatory terminology and explicit verification boundaries.

## Regulatory authorities (`GET /api/v1/accreditation/authorities`)

Retrieve mapped national councils, ministries, and accreditation agencies across Africa (optionally filtered by ISO alpha-2 `country`):

```bash
curl -sS "http://127.0.0.1:8000/api/v1/accreditation/authorities?country=KE"
```

## Accreditation status definitions (`GET /api/v1/accreditation/statuses`)

Fetch the canonical vocabulary of accreditation statuses and their definitions:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/accreditation/statuses"
```

Supported statuses:

- `accredited`: Formally accredited or chartered by the national authority.
- `provisionally_accredited`: Operating under a temporary or provisional license pending full charter.
- `registered`: Officially registered on a statutory government or regulatory list.
- `recognised`: Recognised by a competent national education body.
- `suspended`: Accreditation or operating authority is currently suspended.
- `revoked`: Accreditation or operating license has been revoked.
- `expired`: Recorded validity window has elapsed.
- `not_verified`: Regulatory accreditation status has not yet been independently reconciled.
- `unknown`: Accreditation status could not be determined from available sources.

## Searching accreditation records (`GET /api/v1/accreditation/search`)

Filter accreditation records by `country`, `status`, `authority` (abbreviation or name substring), or institution query `q`:

### Python example

```python
import httpx

response = httpx.get(
    "http://127.0.0.1:8000/api/v1/accreditation/search",
    params={"country": "UG", "status": "not_verified", "page_size": 10},
    timeout=10.0,
)
response.raise_for_status()
payload = response.json()
print(f"Found {payload['pagination']['total']} records")
```

### JavaScript example

```javascript
const params = new URLSearchParams({ country: "KE", authority: "CUE" });
const response = await fetch(
  `http://127.0.0.1:8000/api/v1/accreditation/search?${params.toString()}`
);
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const { data } = await response.json();
console.log(data.length);
```

## Institution accreditation history

Retrieve all accreditation records linked to one institution via:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/institutions/AUA-UG-000028/accreditation"
```
