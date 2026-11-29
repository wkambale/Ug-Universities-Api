# Search and filtering

African Universities API provides two complementary query endpoints: structured catalog filtering at `/api/v1/institutions` and accent-insensitive name and alias search at `/api/v1/institutions/search`.

## Structured filtering (`GET /api/v1/institutions`)

Combine any of the following query parameters:

| Parameter | Values or format | Notes |
| --- | --- | --- |
| `country` | ISO 3166-1 alpha-2 (`UG`, `KE`, `TZ`, `RW`, `BI`, `SS`, `ET`) | Case-insensitive |
| `institution_type` | `university`, `university_college`, `technical_university`, `polytechnic`, `college_of_higher_education`, `specialised_higher_education_institution`, `other_recognised_higher_education_institution` | Exact enum filter |
| `ownership` | `public`, `private`, `religious`, `military`, `other`, `unknown` | Separated from institution type |
| `accreditation_status` | `accredited`, `provisionally_accredited`, `registered`, `recognised`, `suspended`, `revoked`, `expired`, `not_verified`, `unknown` | Matches linked accreditation records |
| `verification_status` | `verified`, `partially_verified`, `unverified`, `disputed`, `inactive` | Record-level verification state |
| `city` | Partial city name (case and accent folded) | Matches linked campus cities |
| `region` | Partial region or province name | Matches linked campus regions |
| `is_active` | `true` (default) or `false` | Controls archived or inactive visibility |
| `has_verified_domain` | `true` or `false` | Filters institutions having at least one verified domain |
| `search` | Text substring | Matches name, official name, abbreviation, and domain |
| `ordering` | `name`, `-name`, `established_year`, `-established_year`, `aua_id`, `-aua_id`, `created_at`, `-created_at` | Allowlisted fields only |
| `page`, `page_size` | `page >= 1`, `1 <= page_size <= 100` (default `20`) | Pagination links preserve active filters |

## Accent-insensitive and former-name search (`GET /api/v1/institutions/search`)

Use `/api/v1/institutions/search?q=<query>` when searching by official name, diacritic-stripped spelling (for example `Universite du Burundi`), abbreviation, domain, alternative name, or documented former name.

### cURL example

```bash
curl -sS "http://127.0.0.1:8000/api/v1/institutions/search?q=universite&country=BI"
```

### Python example

```python
import httpx

response = httpx.get(
    "http://127.0.0.1:8000/api/v1/institutions/search",
    params={"q": "nairobi", "country": "KE", "page_size": 10},
    timeout=10.0,
)
response.raise_for_status()
for item in response.json()["data"]:
    print(item["id"], item["name"])
```

### JavaScript example

```javascript
const params = new URLSearchParams({
  country: "KE",
  ownership: "public",
  ordering: "name",
  page_size: "10",
});
const res = await fetch(`http://127.0.0.1:8000/api/v1/institutions?${params.toString()}`);
if (!res.ok) throw new Error(`HTTP ${res.status}`);
const { data, pagination } = await res.json();
console.log(`Loaded ${data.length} of ${pagination.total} matching institutions`);
```

## Identity resolution (`GET /api/v1/resolve/{identifier}`)

Resolve an institution by permanent `AUA-*` ID, URL slug, external identifier (`scheme:value`), documented former name, or merger lineage:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/resolve/AUA-UG-000028"
```
