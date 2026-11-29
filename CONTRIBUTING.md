# Contributing to African Universities API

Thank you for contributing to African Universities API. Bug fixes, dataset corrections, country data packs, tests, and documentation improvements are welcome.

## Development setup

### Prerequisites

- Python 3.12 or newer
- Git
- Docker (optional, for testing the container build and PostgreSQL locally)

### Fork, clone, and install

1. Fork `https://github.com/wkambale/africa-universities-api` on GitHub and clone your fork:

```bash
git clone https://github.com/your-username/africa-universities-api.git
cd africa-universities-api
git remote add upstream https://github.com/wkambale/africa-universities-api.git
```

2. Create a Python 3.12 virtual environment and install development dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

3. Copy the environment template and adjust values for local development:

```bash
cp .env.example .env
```

4. Apply database migrations, seed the dataset, and run the server:

```bash
alembic upgrade head
python scripts/seed.py
uvicorn app.main:app --reload
```

The API listens on `http://127.0.0.1:8000` with Swagger UI at `/docs`, ReDoc at `/redoc`, and the developer portal at `/portal`.

## Updating university records

All canonical seed records live in `uganda-universities-domains.json`. When adding or correcting an institution:

- Provide a unique `name` (1 to 255 characters), a non-empty `abbrev` (up to 20 characters), a `location` (1 to 100 characters), and a valid `type` (`public`, `private`, or `military`).
- Provide verified WGS84 coordinates within Uganda bounds (`latitude` between -2.0 and 5.0, `longitude` between 29.0 and 36.0).
- Use lowercase domain names in `domains` and valid `http://` or `https://` URLs in `web_pages`.
- Keep `alpha_two_code` set to `"UG"`, `alpha_three_code` set to `"UGA"`, and `country` set to `"Uganda"`.
- Run `pytest tests/test_migrations_and_seed.py -v` to confirm every record validates against `UniversityCreate` and seeds idempotently.

## Verification before opening a pull request

Every pull request must pass all local and CI checks:

```bash
ruff check .
ruff format --check .
mypy app/ tests/
bandit -r app/ -ll
pip-audit --desc
pytest --cov=app --cov-report=term-missing --cov-fail-under=85 -v
```

## Editorial and UI standards

Keep documentation, pull request descriptions, comments, and portal markup consistent with project standards:

- Use sentence case for headings, labels, and buttons.
- Do not use em dashes, en dashes, or emoji characters anywhere in repository files.
- Write `and` instead of `&` in headings, navigation, and prose.
- Keep all code blocks syntactically valid (automated tests parse Python and JSON snippets in documentation).
- Follow WCAG 2.2 AA accessibility and semantic CSS design tokens when updating `index.html`.

## Pull request workflow

1. Sync your local `main` branch with `upstream/main`:

```bash
git fetch upstream
git checkout main
git merge --ff-only upstream/main
```

2. Create a focused branch for one issue or change:

```bash
git checkout -b fix/short-description
```

3. Commit your changes cleanly with a Developer Certificate of Origin sign-off (`-s`):

```bash
git commit -s -m "Clear imperative summary of change"
```

4. Push your branch and open a pull request targeting `main` on `wkambale/africa-universities-api`. Reference the linked issue (`Closes #<number>`) and include verification notes in the description.
