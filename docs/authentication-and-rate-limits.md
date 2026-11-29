# Authentication and rate limits

African Universities API keeps public read access open without API keys while restricting administrative write endpoints and bounding abusive traffic.

## Public read access

All `GET` routes under `/api/v1/`, `/health`, `/ready`, and `/portal` are publicly readable without authentication headers. Public responses never expose private contributor details or internal administrative metadata.

## Administrative bearer authentication

Write endpoints (`POST`, `PUT`, `PATCH`, and `DELETE`) require an administrative bearer token configured via the `ADMIN_TOKEN` environment variable on the server.

Pass the token in the `Authorization` header:

```bash
curl -sS -X PATCH "http://127.0.0.1:8000/api/v1/institutions/AUA-UG-000028" \
  -H "Authorization: Bearer YOUR_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"abbreviation": "MAK"}'
```

Python example using `httpx`:

```python
import os
import httpx

token = os.environ["ADMIN_TOKEN"]
headers = {"Authorization": f"Bearer {token}"}

response = httpx.patch(
    "http://127.0.0.1:8000/api/v1/institutions/AUA-UG-000028",
    headers=headers,
    json={"abbreviation": "MAK"},
    timeout=10.0,
)
response.raise_for_status()
print(response.json()["data"]["id"])
```

JavaScript example using `fetch`:

```javascript
const response = await fetch("http://127.0.0.1:8000/api/v1/institutions/AUA-UG-000028", {
  method: "PATCH",
  headers: {
    Authorization: `Bearer ${process.env.ADMIN_TOKEN}`,
    "Content-Type": "application/json",
  },
  body: JSON.stringify({ abbreviation: "MAK" }),
});
if (!response.ok) {
  throw new Error(`Write failed with status ${response.status}`);
}
```

### Authentication status codes

- `401 Unauthorized`: Missing `Authorization` header or non-`Bearer` scheme.
- `403 Forbidden`: Supplied bearer token does not match the configured server secret (verified via constant-time comparison).

## Request limits and traffic controls

| Control | Default behavior | Error response |
| --- | --- | --- |
| Request body size cap | Rejects payloads above `1 MiB` (`MAX_REQUEST_BODY_BYTES`) | `413 Request Entity Too Large` |
| Write rate limit | Sliding-window limit per client IP on `POST`, `PUT`, `PATCH`, `DELETE` | `429 Too Many Requests` with `Retry-After` |
| Export rate limit | Sliding-window limit per client IP on `/api/v1/export/*` and legacy `/export/*` | `429 Too Many Requests` with `Retry-After` |
| Security headers | Sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Content-Security-Policy`, and `Cache-Control: no-store` on writes | Applied automatically |

## CORS configuration

Cross-origin browser requests are controlled explicitly via `CORS_ORIGINS` (comma-separated allowed origins). Wildcard `*` origins are rejected in non-development environments when credentials are enabled.
