[![GitHub license](https://img.shields.io/github/license/wkambale/africa-universities-api)](https://github.com/wkambale/africa-universities-api/blob/main/LICENSE)
[![GitHub issues](https://img.shields.io/github/issues/wkambale/africa-universities-api)](https://github.com/wkambale/africa-universities-api/issues)
[![GitHub stars](https://img.shields.io/github/stars/wkambale/africa-universities-api)](https://github.com/wkambale/africa-universities-api/stargazers)
[![CI](https://github.com/wkambale/africa-universities-api/actions/workflows/test.yml/badge.svg)](https://github.com/wkambale/africa-universities-api/actions/workflows/test.yml)

# African Universities API

Open-data higher education infrastructure providing structured, verifiable institutional, geographic, domain, and accreditation data for universities across Africa. Built with FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, PostgreSQL, and Docker.

Browse the interactive public portal at [wkambale.github.io/africa-universities-api](https://wkambale.github.io/africa-universities-api/) or at `/portal` when running the server locally. Read the full developer documentation suite in [docs/index.md](docs/index.md).

Currently serving 54 African countries in the reference dataset, 40 mapped national regulatory source registers, Uganda's 47-institution baseline pack, and Phase 2 East Africa starter data packs (`KE`, `TZ`, `RW`, `BI`, `SS`, `ET`) with explicit verification states and zero fabricated records.

## Developer documentation

- [Documentation index](docs/index.md)
- [Quickstart (cURL, Python, JavaScript)](docs/quickstart.md)
- [Complete API v1 reference](docs/api-reference.md)
- [Search, filtering, and identity resolution](docs/search-and-filtering.md)
- [Institutional domain lookup](docs/domain-lookup.md)
- [Accreditation authorities and statuses](docs/accreditation.md)
- [Geographic queries and nearby search](docs/geographic-queries.md)
- [Bulk downloads and licensing](docs/bulk-downloads.md)
- [Data provenance and verification](docs/data-provenance.md)
- [Legacy migration guide](docs/migration-guide.md)
- [Country data pack onboarding](docs/country-onboarding.md)

## Features

- **47 accredited universities**: Verified public and private institutions across Uganda with abbreviations and coordinates.
- **Geographic endpoint**: Dedicated `/api/v1/universities/geo` endpoint returning latitude and longitude points for map rendering.
- **Safe search and filtering**: Case-insensitive filtering by type, town, or text query with escaped LIKE wildcards and allowlisted ordering fields.
- **Offset pagination**: Configurable `page` and `page_size` bounds with filter-preserving `next` and `previous` links.
- **Aggregate statistics**: Active counts grouped by institution type and top 10 locations.
- **Formula-safe exports**: Download active or archived records as JSON or spreadsheet-safe CSV attachments.
- **Authenticated admin writes**: Constant-time bearer token checks for create, full replace (`PUT`), partial update (`PATCH`), and soft-delete (`DELETE`) routes.
- **Typed OpenAPI 3.1 contracts**: Complete Pydantic v2 request, response, and error envelopes published at `/openapi.json`, `/docs`, and `/redoc`.

## Tech stack

| Layer | Technology |
|---|---|
| Framework | FastAPI (async) |
| ORM and migrations | SQLAlchemy 2.0 (async) and Alembic |
| Database | PostgreSQL 15 (and SQLite for local unit tests) |
| Schemas | Pydantic v2 |
| Container | Non-root Docker image (Python 3.12-slim) |
| CI checks | GitHub Actions (Ruff, Mypy, Bandit, pip-audit, Pytest, PostgreSQL 15, Docker) |

## API endpoints

### Public read endpoints

| Method | Route | Description |
|---|---|---|
| `GET` | `/` | API metadata and documentation links |
| `GET` | `/portal` | Interactive developer documentation portal |
| `GET` | `/docs` | Swagger UI interactive OpenAPI docs |
| `GET` | `/redoc` | ReDoc OpenAPI reference |
| `GET` | `/openapi.json` | Typed OpenAPI 3.1 schema |
| `GET` | `/api/v1/universities/` | Paginated, filterable university list |
| `GET` | `/api/v1/universities/{id}` | Retrieve a single university by ID |
| `GET` | `/api/v1/universities/geo` | Active universities with coordinates |
| `GET` | `/api/v1/universities/domains` | Sorted list of all active domains |
| `GET` | `/api/v1/universities/locations` | Sorted list of distinct locations |
| `GET` | `/api/v1/universities/types` | Valid university type enum values |
| `GET` | `/api/v1/universities/count` | Active university counts by type |
| `GET` | `/api/v1/universities/export/json` | Download dataset as JSON attachment |
| `GET` | `/api/v1/universities/export/csv` | Download dataset as formula-safe CSV attachment |
| `GET` | `/api/v1/stats/` | Aggregate totals and breakdowns |
| `GET` | `/health` | Process liveness probe |
| `GET` | `/ready` | Database readiness probe |

### Admin write endpoints

Admin routes require `Authorization: Bearer <ADMIN_TOKEN>`. Missing tokens return `401 Unauthorized`; invalid tokens return `403 Forbidden`.

| Method | Route | Description |
|---|---|---|
| `POST` | `/api/v1/universities/` | Create a university (`201 Created`, `409 Conflict` on duplicate name) |
| `PUT` | `/api/v1/universities/{id}` | Full replacement accepting `UniversityCreate` |
| `PATCH` | `/api/v1/universities/{id}` | Partial update or reactivation (`is_active: true`) |
| `DELETE` | `/api/v1/universities/{id}` | Soft-delete by setting `is_active` to `false` |

### Query parameters

```text
?type=public           Filter by type (public, private, military)
?location=Kampala      Case-insensitive partial town match (max 100 chars)
?search=makerere       Search across name, abbrev, and location (max 100 chars)
?is_active=true        Show active (default) or soft-deleted records
?ordering=-established Sort by allowlisted field (prefix - for descending)
?page=2&page_size=20   Offset pagination (default 20, max 100)
```

Allowed `ordering` fields: `id`, `name`, `abbrev`, `location`, `type`, `established`, `created_at`, `updated_at`.

### Quick client example

```python
import httpx

response = httpx.get(
    "http://127.0.0.1:8000/api/v1/universities/",
    params={"type": "public", "ordering": "name", "page_size": 10},
    timeout=10.0,
)
response.raise_for_status()
for university in response.json()["results"]:
    print(university["name"], university["location"])
```

## Local development

### Prerequisites

- Python 3.12 or newer
- PostgreSQL 15 or newer (optional for unit tests, which run on in-memory SQLite by default)

### Setup

```bash
git clone https://github.com/wkambale/africa-universities-api.git
cd africa-universities-api

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements-dev.txt
cp .env.example .env
```

Update `.env` with your local `DATABASE_URL`, `ADMIN_TOKEN`, `SECRET_KEY`, and `CORS_ORIGINS`.

### Database migrations and seeding

Apply Alembic migrations and seed the 47 accredited universities (the seed script is idempotent and safe to run multiple times):

```bash
alembic upgrade head
python scripts/seed.py
```

### Start the development server

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/portal` for the developer portal or `http://127.0.0.1:8000/docs` for Swagger UI.

### Quality, security, and test checks

Run the same checks enforced by GitHub Actions before pushing:

```bash
ruff check .
ruff format --check .
mypy app/ tests/
bandit -r app/ -ll
pip-audit --desc
pytest --cov=app --cov-report=term-missing --cov-fail-under=85 -v
```

To run the test suite against a local PostgreSQL instance:

```bash
TEST_DATABASE_URL="postgresql+asyncpg://api_user:password@127.0.0.1:5432/universities_test" \
  pytest tests/ -v
```

### Docker

The container image runs as a non-root `app` user and binds to `${PORT:-8080}`:

```bash
docker build -t africa-universities-api .
docker run -p 8080:8080 --env-file .env africa-universities-api
```

## Dataset

The canonical dataset lives in `uganda-universities-domains.json`. Each record follows this schema:

```json
{
  "name": "Makerere University",
  "abbrev": "MAK",
  "location": "Makerere",
  "type": "public",
  "established": 1922,
  "latitude": 0.33375,
  "longitude": 32.56752,
  "domains": ["mak.ac.ug"],
  "web_pages": ["http://www.mak.ac.ug/"],
  "alpha_two_code": "UG",
  "alpha_three_code": "UGA",
  "country": "Uganda"
}
```

## Contributing and security

- Read [CONTRIBUTING.md](CONTRIBUTING.md) for local setup, dataset update guidelines, and pull request standards.
- Read [GOVERNANCE.md](GOVERNANCE.md), [DATA_POLICY.md](DATA_POLICY.md), and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for data licensing, review rules, and community standards.
- Read [SECURITY.md](SECURITY.md) for vulnerability reporting and security architecture details.
- Review [CHANGELOG.md](CHANGELOG.md) for release history.

## License

Released under the [MIT License](https://github.com/wkambale/africa-universities-api/blob/main/LICENSE).

## Author

Created by [Wesley Kambale](https://kambale.dev).
