# Architecture audit and migration plan

This document records the baseline technical audit of African Universities API before expanding from the single-table Uganda implementation into the continental multi-entity architecture.

## 1. Existing application architecture

The service is a typed asynchronous FastAPI application running on Python 3.12+ with SQLAlchemy 2.0, Alembic, and Pydantic v2.

### Module inventory

| Path | Role |
|---|---|
| `app/main.py` | FastAPI application factory, lifespan hook, CORS, security headers, exception handlers, root and `/portal` routes |
| `app/config.py` | `pydantic-settings` configuration with secret redaction and production startup validation |
| `app/database.py` | Async SQLAlchemy engine (`pool_size=5`, `max_overflow=10`, `pool_pre_ping=True`, `pool_recycle=1800` for PostgreSQL) and `get_db` dependency |
| `app/dependencies.py` | Constant-time HTTP bearer token validation (`require_admin`) failing closed on blank secrets |
| `app/core/exceptions.py` | Global handlers normalizing `500`, `StarletteHTTPException`, and `RequestValidationError` into `ErrorResponse` |
| `app/core/health.py` | `/health` liveness probe and `/ready` PostgreSQL/SQLite connectivity probe |
| `app/core/logging.py` | `JsonLogFormatter` (Cloud Logging compatible) and `RequestLoggingMiddleware` propagating `X-Request-ID` |
| `app/core/responses.py` | Typed `ErrorResponse`, `MessageResponse`, `StringListResponse`, `CountByTypeResponse`, and JSON helpers |
| `app/core/security.py` | Pure-ASGI `RequestSizeLimitMiddleware` (`1 MiB` default, HTTP `413`) and sliding-window `RateLimitMiddleware` (HTTP `429` with `Retry-After`) |
| `app/universities/` | Legacy single-table `University` model, allowlisted `UniversityFilters`, `UniversityRepository`, Pydantic v2 schemas, and routes |
| `app/stats/router.py` | Aggregate counts (`total`, `active`, `by_type`, top 10 `by_location`) |
| `scripts/seed.py` | Idempotent upsert script validating records through `UniversityCreate` and preserving `0.0` coordinates |
| `index.html` | Self-contained developer portal served at `/portal` and published to GitHub Pages |

### Middleware execution order

Requests enter middleware in this outer-to-inner order:

1. `RequestLoggingMiddleware` (assigns or echoes validated `X-Request-ID`, logs latency and status)
2. `SecurityHeadersMiddleware` (sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, route-scoped `Content-Security-Policy`, `Cache-Control: no-store` on writes, and HSTS in production)
3. `RateLimitMiddleware` (sliding-window cap on write and export endpoints)
4. `RequestSizeLimitMiddleware` (bounds declared and streamed request bodies up front before JSON parsing)
5. `CORSMiddleware` (explicit origin allowlist, `allow_credentials=False`)

## 2. Current database schema and migrations

A single table `universities` is managed by `alembic/versions/0001_create_universities_table.py`.

| Column | Type | Constraints |
|---|---|---|
| `id` | `Integer` | Primary key, indexed |
| `name` | `String(255)` | Unique, not null, indexed |
| `abbrev` | `String(20)` | Nullable |
| `location` | `String(100)` | Not null, indexed |
| `type` | `String(20)` | Not null, indexed (`public`, `private`, `military`) |
| `domains` | `StringArray` | PostgreSQL `ARRAY(String)` / SQLite JSON `Text`, not null |
| `web_pages` | `StringArray` | PostgreSQL `ARRAY(String)` / SQLite JSON `Text`, not null |
| `latitude`, `longitude` | `Float` | Nullable |
| `established` | `Integer` | Nullable |
| `logo_url` | `String(500)` | Nullable |
| `alpha_two_code`, `alpha_three_code`, `country` | `String` | Defaults `UG`, `UGA`, `Uganda` |
| `is_active` | `Boolean` | Default `true`, indexed (soft delete) |
| `created_at`, `updated_at` | `DateTime(timezone=True)` | Server timestamps |

### Schema limitations requiring expansion

- Conflates ownership (`public`, `private`, `military`) with institution category (`university`, `university_college`, `technical_university`, `polytechnic`).
- Cannot model multiple campuses per institution without duplicating the institution row.
- Stores domains as an unstructured string array with no verification state, primary flag, or source provenance.
- Has no representation for regulatory authorities, accreditation records, source citations, external identifiers, institutional mergers, or field-level audit history.
- Exposes auto-increment integer primary keys instead of immutable public institutional identifiers (`AUA-{COUNTRY}-{IDENTIFIER}`).

## 3. Existing API compatibility inventory

All routes below must remain operational and contract-compatible throughout the transition to `/api/v1/institutions/*`:

| Method | Route | Compatibility contract |
|---|---|---|
| `GET` | `/` | `RootResponse` metadata JSON |
| `GET` | `/portal`, `/docs`, `/redoc`, `/openapi.json` | Developer portal and typed OpenAPI 3.1 schema |
| `GET` | `/health`, `/ready` | Liveness (`{"status": "ok"}`) and DB readiness (`{"status": "ready"}` or `503`) |
| `GET` | `/api/v1/universities/` | `UniversityListResponse` with offset pagination, filter-preserving `next` and `previous` URLs, allowlisted `ordering`, escaped `search` and `location`, `type`, `is_active` |
| `GET` | `/api/v1/universities/{id}` | `UniversityResponse` or `404` `ErrorResponse` |
| `GET` | `/api/v1/universities/geo` | `UniversityGeoListResponse` for active rows with coordinates |
| `GET` | `/api/v1/universities/domains`, `/locations`, `/types` | `StringListResponse` |
| `GET` | `/api/v1/universities/count` | `CountByTypeResponse` |
| `GET` | `/api/v1/universities/export/json`, `/export/csv` | Active-default attachment exports with CSV formula neutralization |
| `POST` | `/api/v1/universities/` | Admin bearer auth, `201 Created`, `409 Conflict` on duplicate name |
| `PUT` | `/api/v1/universities/{id}` | Admin bearer auth, full replacement (`UniversityCreate`), `404`/`409` |
| `PATCH` | `/api/v1/universities/{id}` | Admin bearer auth, partial update (`UniversityUpdate`), supports `is_active: true` reactivation |
| `DELETE` | `/api/v1/universities/{id}` | Admin bearer auth, soft delete setting `is_active = false` |
| `GET` | `/api/v1/stats/` | `StatsResponse` (`total`, `active`, `by_type`, top 10 `by_location`) |

## 4. Uganda baseline dataset quality audit

Inspection of `uganda-universities-domains.json` establishes the baseline:

- **Record count**: 47 unique institutions (37 `private`, 10 `public`, 0 `military`), covering 33 distinct towns led by Kampala (9), Lira (2), Mbarara (2), Gulu (2), and Mbale (2).
- **Completeness**: All 47 records have non-empty abbreviations (including `BU` and `CBU`), founding years, domains, web pages, and coordinates within Uganda bounds.
- **Known data gaps to resolve in Milestone 3**:
  - All 47 `web_pages` entries still use plain `http://` URLs and require verification before updating to `https://`.
  - No record carries regulatory accreditation status, National Council for Higher Education (NCHE) charter status, or validity dates.
  - No record carries source provenance URLs or source access timestamps; consequently, migrated baseline records must be explicitly labeled `partially_verified` or `unverified` rather than falsely marked `verified` until linked to authoritative sources.
  - Multi-campus institutions currently store only one location and one coordinate pair.

## 5. CI, security, and test baseline

- **Test suite**: 66 passing tests at 95.19% statement coverage across SQLite and PostgreSQL 15.
- **CI jobs (`.github/workflows/test.yml`)**: `lint-typecheck` (`ruff`, `mypy`), `security` (`bandit`, `pip-audit`), `test` (Python 3.12 and 3.13 with 85% coverage gate), `postgres-integration` (Alembic upgrade, idempotent double-seed, downgrade, and full pytest suite against PostgreSQL 15), and `docker` (non-root container build and runtime smoke checks for `/health`, `/ready`, `/portal`, and `X-Request-ID`).
- **Pages deployment (`.github/workflows/docs.yml`)**: Publishes the developer portal cleanly to `https://wkambale.github.io/africa-universities-api/`.

## 6. Migration plan and risk controls

### Staged rollout

1. **Milestone 1**: Add ISO 3166-1 reference data for all 54 African countries (`data/countries.json`) and governance policies (`GOVERNANCE.md`, `CODE_OF_CONDUCT.md`, `DATA_POLICY.md`).
2. **Milestone 2**: Add canonical multi-entity tables (`countries`, `institutions`, `campuses`, `domains`, `regulatory_authorities`, `accreditation_records`, `sources`, `institution_sources`, `institution_identifiers`, `institution_mergers`, `change_logs`) via reversible Alembic migration `0002_*`, assign immutable `AUA-{CC}-{NNNNNN}` identifiers, and map legacy `/api/v1/universities/*` onto the canonical tables while keeping legacy integer IDs stable via a dedicated compatibility column (`legacy_university_id`).
3. **Milestone 3**: Migrate Uganda's 47 records into `data/countries/UG/` paired with `data/sources/countries/UG.json` and explicit verification states.
4. **Milestone 4**: Expose `/api/v1/institutions/*`, `/api/v1/resolve/{identifier}`, `/api/v1/countries/*`, `/api/v1/domains/*`, `/api/v1/accreditation/*`, `/api/v1/geo/*`, `/api/v1/stats/*`, `/api/v1/changes`, and versioned `/api/v1/export/*` routes.
5. **Milestones 5 to 7**: Deliver repeatable ingestion and duplicate detection, East Africa and regional source registers, public directory and coverage portal, documentation suite, Python and TypeScript SDKs, response caching, backups, and operational runbooks.

### Key risks and mitigations

| Risk | Mitigation |
|---|---|
| Breaking existing `/api/v1/universities/*` consumers | Keep all 66 baseline tests intact as mandatory regression checks and preserve legacy integer IDs on canonical institution rows. |
| Misrepresenting unverified legacy data as accredited | Model `verification_status` separately from `accreditation_records` and default legacy records without regulator citations to `partially_verified` or `unverified`. |
| SQLite vs PostgreSQL dialect drift in migrations | Use portable SQLAlchemy column types and execute `alembic upgrade head` and `alembic downgrade` in both local SQLite tests and PostgreSQL 15 CI. |
| Irreversible schema changes during expansion | Keep every Alembic migration additive first, with working `downgrade()` functions tested in CI. |
