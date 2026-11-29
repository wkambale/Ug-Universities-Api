# API reference

All canonical routes share the `/api/v1/` prefix. Every path below reflects the live OpenAPI 3.1 schema served at `/openapi.json`.

## Service and discovery routes

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/` | API metadata and route index |
| `GET` | `/health` | Liveness probe |
| `GET` | `/ready` | Database connectivity readiness probe |
| `GET` | `/portal` | Embedded public web portal and live explorer |

## Institutions and identity resolution

| Method | Path | Query parameters | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/institutions` | `country`, `institution_type`, `ownership`, `accreditation_status`, `verification_status`, `city`, `region`, `is_active`, `has_verified_domain`, `search`, `ordering`, `page`, `page_size` | Public |
| `POST` | `/api/v1/institutions` | JSON body | Bearer |
| `GET` | `/api/v1/institutions/search` | `q`, `country`, `page`, `page_size` | Public |
| `GET` | `/api/v1/institutions/{identifier}` | Path `identifier` (`AUA-*` ID or slug) | Public |
| `PATCH` | `/api/v1/institutions/{identifier}` | Path `identifier`, JSON body | Bearer |
| `GET` | `/api/v1/institutions/{identifier}/campuses` | Path `identifier` | Public |
| `POST` | `/api/v1/institutions/{identifier}/campuses` | Path `identifier`, JSON body | Bearer |
| `GET` | `/api/v1/institutions/{identifier}/domains` | Path `identifier` | Public |
| `GET` | `/api/v1/institutions/{identifier}/accreditation` | Path `identifier` | Public |
| `GET` | `/api/v1/institutions/{identifier}/sources` | Path `identifier` | Public |
| `GET` | `/api/v1/resolve/{identifier}` | Resolve AUA ID, slug, `scheme:value` external ID, former name, or merger target | Public |

## Countries

| Method | Path | Query parameters | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/countries` | `subregion`, `coverage_status`, `has_institutions` | Public |
| `GET` | `/api/v1/countries/{code}` | ISO 3166-1 alpha-2 `code` (returns country metadata and authorities) | Public |
| `GET` | `/api/v1/countries/{code}/institutions` | `institution_type`, `ownership`, `verification_status`, `page`, `page_size` | Public |
| `GET` | `/api/v1/countries/{code}/stats` | Country institutional breakdown | Public |

## Domains

| Method | Path | Query parameters | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/domains` | `country`, `verification_status`, `is_primary`, `page`, `page_size` | Public |
| `GET` | `/api/v1/domains/lookup` | `domain` (supports exact domain, subdomain, or email domain input) | Public |

## Accreditation

| Method | Path | Query parameters | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/accreditation/authorities` | `country` | Public |
| `GET` | `/api/v1/accreditation/statuses` | None (returns canonical status definitions) | Public |
| `GET` | `/api/v1/accreditation/search` | `country`, `status`, `authority`, `q`, `page`, `page_size` | Public |

## Geographic discovery

| Method | Path | Query parameters | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/geo/institutions` | `country` | Public |
| `GET` | `/api/v1/geo/campuses` | `country`, `city` | Public |
| `GET` | `/api/v1/geo/nearby` | `lat`, `lng`, `radius_km`, `limit` | Public |

## Public change history and bulk exports

| Method | Path | Query parameters | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/changes` | `since`, `entity_type`, `institution`, `page`, `page_size` | Public |
| `GET` | `/api/v1/export/json` | `country`, `is_active` | Public (rate limited) |
| `GET` | `/api/v1/export/csv` | `country`, `is_active` | Public (rate limited) |
| `GET` | `/api/v1/export/countries/{code}` | `format` (`json` or `csv`), `is_active` | Public (rate limited) |

## Statistics

| Method | Path | Description | Auth |
| --- | --- | --- | --- |
| `GET` | `/api/v1/stats/countries` | Continental coverage counts across all 54 African countries | Public |
| `GET` | `/api/v1/stats/institutions` | Institution, ownership, verification, campus, domain, and review queue metrics | Public |
| `GET` | `/api/v1/stats/accreditation` | Accreditation record and regulatory authority statistics | Public |
| `GET` | `/api/v1/stats/` | Legacy university statistics endpoint | Public |

## Legacy university compatibility routes

Maintained for backwards compatibility (see [migration-guide.md](migration-guide.md)):

| Method | Path | Auth |
| --- | --- | --- |
| `GET` | `/api/v1/universities/` | Public |
| `POST` | `/api/v1/universities/` | Bearer |
| `GET` | `/api/v1/universities/{id}` | Public |
| `PUT` | `/api/v1/universities/{id}` | Bearer |
| `PATCH` | `/api/v1/universities/{id}` | Bearer |
| `DELETE` | `/api/v1/universities/{id}` | Bearer |
| `GET` | `/api/v1/universities/geo` | Public |
| `GET` | `/api/v1/universities/domains` | Public |
| `GET` | `/api/v1/universities/locations` | Public |
| `GET` | `/api/v1/universities/types` | Public |
| `GET` | `/api/v1/universities/count` | Public |
| `GET` | `/api/v1/universities/export/json` | Public (rate limited) |
| `GET` | `/api/v1/universities/export/csv` | Public (rate limited) |
