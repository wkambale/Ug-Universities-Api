# Changelog

All notable changes to African Universities API are documented in this file.

The format follows Keep a Changelog and Semantic Versioning.

## [Unreleased]

### Changed

- Renamed the repository, package metadata, logger namespaces, Docker image references, developer portal, and documentation to African Universities API (`wkambale/africa-universities-api`) while preserving backwards-compatible `/api/v1/universities/` routes.

## [2.0.0] - 2026-11-29

### Added

- Typed Pydantic v2 response and error models across every FastAPI endpoint, published in `/openapi.json`, `/docs`, and `/redoc`.
- Consistent JSON error envelopes (`status`, `code`, `message`, optional `details`) across `400`, `401`, `403`, `404`, `405`, `409`, `413`, `422`, `429`, `500`, and `503` responses.
- Pure-ASGI request body size cap middleware (`413`) and sliding-window rate limiting on write and export routes (`429` with `Retry-After`).
- Structured JSON request logging with `X-Request-ID` propagation in `app/core/logging.py`.
- Initial Alembic migration (`alembic/versions/0001_create_universities_table.py`) supporting both PostgreSQL and SQLite.
- Redesigned developer documentation portal (`index.html`), served at `/portal` and published via GitHub Pages (`.github/workflows/docs.yml`).
- Six-job GitHub Actions CI suite covering Ruff, Mypy, Bandit, pip-audit, Python 3.12 and 3.13 tests (85% minimum coverage), PostgreSQL 15 migration and integration tests, and non-root Docker smoke tests.
- `pyproject.toml`, `SECURITY.md`, `CHANGELOG.md`, and automated repository hygiene checks.

### Changed

- Migrated ORM definitions to SQLAlchemy 2.0 `Mapped` and `mapped_column` annotations with PostgreSQL `pool_pre_ping` and `pool_recycle` enabled.
- Updated `PUT /api/v1/universities/{id}` to perform full replacement (`UniversityCreate`) while keeping partial updates and `is_active` reactivation on `PATCH`.
- Updated `scripts/seed.py` to upsert idempotently by university name and preserve `0.0` coordinates.
- Populated missing abbreviations (`BU` for Busitema University and `CBU` for Central Buganda University) across the 47-record dataset.
- Rewrote `README.md` and `CONTRIBUTING.md` for the FastAPI and Alembic stack.

### Fixed

- Replaced dynamic reflection ordering with an explicit allowlist and escaped SQL `LIKE` wildcards on search and location queries.
- Neutralized spreadsheet formula injection in CSV exports and defaulted exports to active universities with `Content-Disposition` headers.
- Caught `IntegrityError` across `POST`, `PUT`, and `PATCH` with explicit session rollback and `409 Conflict` responses.
- Preserved URL-encoded active filters in pagination `next` and `previous` links and clamped out-of-range page calculations.
- Redacted secrets from settings output, failed closed on blank tokens, removed raw database error text from `/ready`, and added route-scoped CSP headers.
- Fixed Leaflet, React, tab-scoping, copy-feedback, non-JSON explorer, and WCAG 2.2 AA accessibility issues in the developer portal.

### Removed

- Legacy Django application files, committed virtual environment artifacts, tracked SQLite database and logs, and premature Cloud Run deployment workflow.
