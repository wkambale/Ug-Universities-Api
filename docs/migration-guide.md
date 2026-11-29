# Legacy universities to canonical institutions migration guide

African Universities API preserves all existing `/api/v1/universities/*` endpoints as a backwards-compatible surface while introducing the continental multi-entity model under `/api/v1/institutions/*`, `/api/v1/countries/*`, `/api/v1/domains/*`, and `/api/v1/accreditation/*`.

## Backwards compatibility guarantees

- Every existing `/api/v1/universities/*` route retains its exact JSON response envelope, status codes, query parameters, and CSV/JSON export headers.
- Writes submitted through `POST`, `PUT`, `PATCH`, or `DELETE` on `/api/v1/universities/*` are synchronized atomically into the canonical `countries`, `institutions`, `campuses`, `domains`, and `change_logs` tables.
- Every legacy university receives a permanent public identifier (`AUA-{COUNTRY}-{IDENTIFIER}`, for example `AUA-UG-000001`) that never changes when an institution renames or updates its domain.

## Endpoint mapping

| Legacy route | Canonical equivalent | Notes |
|---|---|---|
| `GET /api/v1/universities/` | `GET /api/v1/institutions` | Supports multi-country filters (`country`, `institution_type`, `ownership`, `verification_status`, `accreditation_status`) |
| `GET /api/v1/universities/{id}` | `GET /api/v1/institutions/{aua_id_or_slug}` | Use permanent `AUA-*` IDs instead of integer database IDs |
| `GET /api/v1/universities/geo` | `GET /api/v1/geo/institutions` and `GET /api/v1/geo/campuses` | Supports multi-campus coordinates and nearby radius queries |
| `GET /api/v1/universities/domains` | `GET /api/v1/domains` and `GET /api/v1/domains/lookup?domain=...` | Exposes domain verification state and supporting evidence |
| `GET /api/v1/universities/locations` | `GET /api/v1/countries/{code}` and campus queries | Cities and regions are modeled per campus |
| `GET /api/v1/universities/count` | `GET /api/v1/stats/institutions` and `GET /api/v1/stats/countries` | Breaks down counts by country, type, ownership, and verification state |
| `GET /api/v1/universities/export/json` | `GET /api/v1/export/json` and `GET /api/v1/export/countries/{code}` | Adds dataset version, generation timestamp, and attribution |
| `GET /api/v1/universities/export/csv` | `GET /api/v1/export/csv` | Preserves formula-safe cell escaping |

## Field mapping

| Legacy field (`UniversityOut`) | Canonical field |
|---|---|
| `id` (integer) | `aua_id` (immutable public ID such as `AUA-UG-000001`) and `slug` |
| `type` (`public`, `private`, `military`) | `ownership` (independent from `institution_type`) |
| `abbrev` | `abbreviation` |
| `location`, `latitude`, `longitude` | Main entry in `campuses[]` (`city`, `latitude`, `longitude`, `is_main_campus`) |
| `domains` (string array) | Structured `domains[]` (`domain`, `domain_type`, `verification_status`, `is_primary`, `source`) |
| `web_pages[0]` | `primary_website` |
| `established` | `established_year` |
| `alpha_two_code`, `alpha_three_code`, `country` | Nested `country` object from ISO 3166-1 `countries` table |
