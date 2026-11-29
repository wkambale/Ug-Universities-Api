# Domain lookup

Institutional domain intelligence helps applications match an academic website or email domain against documented African higher education institutions while clearly communicating verification state and non-affiliation boundaries.

## Lookup endpoint (`GET /api/v1/domains/lookup`)

Pass a domain, subdomain, URL, or email domain in the `domain` query parameter. The server normalizes the input to lowercase Punycode/ASCII and checks for:

1. `exact`: Direct match against a recorded institutional domain (for example `mak.ac.ug`).
2. `parent_domain`: Subdomain match against a recorded parent domain (for example `students.uonbi.ac.ke` matching `uonbi.ac.ke`).
3. `unmatched`: No institutional domain matched. An unmatched result is never presented as proof of fraud.

### Important boundary

Domain lookup reflects recorded institutional domain ownership evidence only. It does **not** verify that an individual person is currently enrolled as a student or employed as staff at the institution. Every response carries an explicit `disclaimer` field stating this boundary.

### cURL example

```bash
curl -sS "http://127.0.0.1:8000/api/v1/domains/lookup?domain=students.uonbi.ac.ke"
```

### Python example

```python
import httpx

email = "applicant@students.uonbi.ac.ke"
domain = email.rsplit("@", maxsplit=1)[-1]

response = httpx.get(
    "http://127.0.0.1:8000/api/v1/domains/lookup",
    params={"domain": domain},
    timeout=10.0,
)
response.raise_for_status()
lookup = response.json()["data"]

if lookup["matched"]:
    inst = lookup["institution"]
    print(f"Matched {inst['name']} ({lookup['match_type']}, {lookup['verification_status']})")
else:
    print("Domain did not match any recorded institution.")
```

### JavaScript example

```javascript
const params = new URLSearchParams({ domain: "mak.ac.ug" });
const response = await fetch(`http://127.0.0.1:8000/api/v1/domains/lookup?${params.toString()}`);
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const { data } = await response.json();
console.log(data.matched, data.match_type, data.disclaimer);
```

### Sample response

```json
{
  "status": "success",
  "data": {
    "query_domain": "students.uonbi.ac.ke",
    "matched": true,
    "match_type": "parent_domain",
    "matched_domain": "uonbi.ac.ke",
    "domain_type": "primary",
    "verification_status": "unverified",
    "last_verified_at": null,
    "institution": {
      "id": "AUA-KE-000001",
      "slug": "university-of-nairobi-ke",
      "name": "University of Nairobi",
      "abbreviation": "UoN",
      "institution_type": "university",
      "ownership": "public",
      "verification_status": "partially_verified",
      "country": {
        "code": "KE",
        "name": "Kenya",
        "subregion": "Eastern Africa"
      }
    },
    "evidence": [],
    "disclaimer": "Domain lookup reflects institutional domain records only and does not verify individual student or staff affiliation."
  },
  "meta": {
    "api_version": "v1",
    "dataset_version": "1.0.0"
  }
}
```

## Listing domains (`GET /api/v1/domains`)

Browse recorded domains across countries with `country`, `verification_status`, `is_primary`, `page`, and `page_size`:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/domains?country=UG&is_primary=true&page_size=20"
```
