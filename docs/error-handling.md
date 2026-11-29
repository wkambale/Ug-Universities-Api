# Error handling

Every error returned by African Universities API uses a predictable JSON envelope so client integrations can parse failures consistently across all endpoints.

## Standard error envelope

```json
{
  "status": "error",
  "code": 404,
  "message": "Institution not found."
}
```

Validation errors (`422 Unprocessable Entity`) also include a `details` array describing each field violation:

```json
{
  "status": "error",
  "code": 422,
  "message": "Validation failed.",
  "details": [
    {
      "loc": ["query", "page_size"],
      "msg": "Input should be less than or equal to 100",
      "type": "less_than_equal"
    }
  ]
}
```

## HTTP status code reference

| Status | Meaning | Recommended client action |
| --- | --- | --- |
| `400` | Malformed request or invalid domain input | Fix request parameters before retrying |
| `401` | Missing bearer token on an admin route | Supply `Authorization: Bearer <ADMIN_TOKEN>` |
| `403` | Invalid admin bearer token | Verify configured server token |
| `404` | Institution, country, or route not found | Check identifier or try `/api/v1/resolve/{identifier}` |
| `409` | Duplicate identifier, slug, or university name | Update the existing resource instead of recreating |
| `413` | Request body exceeds `1 MiB` | Reduce payload size |
| `422` | Schema or query parameter validation failed | Inspect the `details` array |
| `429` | Rate limit window exceeded | Wait for the seconds specified in `Retry-After` |
| `500` | Internal server error | Retry with exponential backoff; report persistent errors |
| `503` | Database unavailable on `/ready` | Wait for service recovery before sending traffic |

## Client handling examples

### Python

```python
import time
import httpx


def fetch_institution(client: httpx.Client, identifier: str) -> dict | None:
    response = client.get(f"/api/v1/institutions/{identifier}")
    if response.status_code == 404:
        return None
    if response.status_code == 429:
        retry_after = int(response.headers.get("Retry-After", "5"))
        time.sleep(min(retry_after, 30))
        response = client.get(f"/api/v1/institutions/{identifier}")
    response.raise_for_status()
    return response.json()["data"]
```

### JavaScript

```javascript
async function fetchInstitution(baseUrl, identifier) {
  const response = await fetch(
    `${baseUrl}/api/v1/institutions/${encodeURIComponent(identifier)}`
  );
  if (response.status === 404) {
    return null;
  }
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(`API ${payload.code}: ${payload.message}`);
  }
  return payload.data;
}
```
