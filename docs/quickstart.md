# Quickstart

All public read endpoints under `/api/v1/` are open without registration or API keys. You can inspect live responses against a local server or any deployed instance in under five minutes.

## 1. Verify server availability

Check the liveness and database readiness endpoints first:

```bash
curl -sS "http://127.0.0.1:8000/health"
curl -sS "http://127.0.0.1:8000/ready"
```

## 2. Query institutions with cURL

Search across names, abbreviations, alternative names, and former names:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/institutions/search?q=makerere"
```

List institutions filtered by country and ownership:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/institutions?country=UG&ownership=public&page_size=5"
```

## 3. Query institutions with Python

Install `httpx` (`pip install httpx`) and run:

```python
import httpx

BASE_URL = "http://127.0.0.1:8000"

with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
    response = client.get(
        "/api/v1/institutions",
        params={"country": "UG", "ownership": "public", "page_size": 5},
    )
    response.raise_for_status()
    payload = response.json()

    for institution in payload["data"]:
        country_code = institution["country"]["code"]
        print(f"{institution['id']} | {institution['name']} ({country_code})")
```

## 4. Query institutions with JavaScript

Node 18+ and modern browsers include `fetch` natively:

```javascript
const baseUrl = "http://127.0.0.1:8000";
const params = new URLSearchParams({
  country: "UG",
  ownership: "public",
  page_size: "5",
});

const response = await fetch(`${baseUrl}/api/v1/institutions?${params.toString()}`);
if (!response.ok) {
  throw new Error(`Request failed with HTTP ${response.status}`);
}

const payload = await response.json();
for (const institution of payload.data) {
  console.log(`${institution.id}: ${institution.name} (${institution.country.code})`);
}
```

## 5. Sample response envelope

Canonical endpoints return a consistent JSON structure with `status`, `data`, `pagination` (for collections), and `meta`:

```json
{
  "status": "success",
  "data": [
    {
      "id": "AUA-UG-000028",
      "slug": "makerere-university-ug",
      "name": "Makerere University",
      "official_name": "Makerere University",
      "abbreviation": "MAK",
      "institution_type": "university",
      "ownership": "public",
      "status": "active",
      "verification_status": "partially_verified",
      "country": {
        "code": "UG",
        "name": "Uganda",
        "subregion": "Eastern Africa"
      }
    }
  ],
  "pagination": {
    "page": 1,
    "page_size": 5,
    "total": 10,
    "total_pages": 2,
    "next": "/api/v1/institutions?country=UG&ownership=public&page=2&page_size=5",
    "previous": null
  },
  "meta": {
    "api_version": "v1",
    "dataset_version": "1.0.0"
  }
}
```

## Interactive OpenAPI docs

Every running instance exposes interactive OpenAPI explorers:

- Swagger UI: `/docs`
- ReDoc: `/redoc`
- Raw OpenAPI 3.1 schema: `/openapi.json`
- Public directory and coverage portal: `/portal`
