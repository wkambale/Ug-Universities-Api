# Security policy

## Supported versions

Security fixes are maintained for the active 2.x release line.

| Version | Supported |
|---|---|
| 2.x | Yes |
| Earlier than 2.0 | No |

## Reporting a vulnerability

Do not open a public GitHub issue for suspected security vulnerabilities.

Instead, report vulnerabilities privately through GitHub Security Advisories for this repository:

- Visit `https://github.com/wkambale/africa-universities-api/security/advisories/new`.
- Include a clear description of the issue, affected files or endpoints, reproduction steps, and potential impact.

You can expect an initial acknowledgement within 72 hours and coordinated disclosure once a fix is verified and released.

## Security controls in this repository

The service implements layered security protections verified continuously in CI:

- **Authentication**: Admin write endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) require an HTTP bearer token validated with constant-time comparison (`secrets.compare_digest`) and fail closed on empty tokens.
- **Configuration hygiene**: `DATABASE_URL`, `ADMIN_TOKEN`, and `SECRET_KEY` are redacted from `Settings.__repr__` and `__str__`. Production mode enforces strong, non-placeholder secrets.
- **Input and query safety**: Sort fields are validated against an explicit column allowlist, SQL `LIKE` wildcards are escaped, and Pydantic v2 validators bound text lengths, numeric ranges, URL schemes, and domain syntax.
- **Export safety**: CSV exports neutralize leading spreadsheet formula characters (`=`, `+`, `-`, `@`, tab, newline) while keeping numeric coordinates intact.
- **Abuse controls**: Pure-ASGI request size middleware enforces a configurable body cap (`1 MiB` default, HTTP `413`), and sliding-window rate limiting guards write and export endpoints (HTTP `429` with `Retry-After`).
- **Response headers**: Every response sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, route-scoped `Content-Security-Policy`, `Cache-Control: no-store` on write methods, and HSTS in production.
- **Container and supply chain**: The Docker image runs as a non-root `app` user, GitHub Actions are SHA-pinned with minimal permissions, and CI runs `bandit` and `pip-audit` on every push and pull request.
