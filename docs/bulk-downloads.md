# Bulk downloads

Bulk export routes provide full continental and country-level datasets in JSON and spreadsheet-safe CSV formats without requiring pagination loops.

## Export endpoints

| Route | Query parameters | Output |
| --- | --- | --- |
| `GET /api/v1/export/json` | `country` (optional alpha-2), `is_active` (`true` default) | Versioned JSON attachment |
| `GET /api/v1/export/csv` | `country` (optional alpha-2), `is_active` (`true` default) | Formula-safe CSV attachment |
| `GET /api/v1/export/countries/{code}` | `format` (`json` or `csv`, default `json`), `is_active` | Single-country export attachment |

## Provenance and attribution headers

Every canonical export response includes reproducible metadata headers:

- `Content-Disposition: attachment; filename="..."`
- `X-Dataset-Version`: Semantic dataset version string
- `X-Generated-At`: ISO 8601 UTC generation timestamp
- `X-Data-Attribution`: Attribution notice referencing `DATA_POLICY.md` and CC BY 4.0

CSV exports neutralize cells beginning with spreadsheet formula characters (`=`, `+`, `-`, `@`, tab, carriage return) while keeping numeric coordinates intact.

## Examples

### cURL

```bash
curl -sS -D - "http://127.0.0.1:8000/api/v1/export/countries/UG?format=json" -o uganda-institutions.json
curl -sS "http://127.0.0.1:8000/api/v1/export/csv?country=KE" -o kenya-institutions.csv
```

### Python

```python
from pathlib import Path
import httpx

response = httpx.get(
    "http://127.0.0.1:8000/api/v1/export/countries/UG",
    params={"format": "json"},
    timeout=30.0,
)
response.raise_for_status()
print("Dataset version:", response.headers.get("X-Dataset-Version"))
print("Attribution:", response.headers.get("X-Data-Attribution"))
Path("uganda-institutions.json").write_bytes(response.content)
```

### JavaScript

```javascript
const response = await fetch("http://127.0.0.1:8000/api/v1/export/json?country=UG");
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const version = response.headers.get("X-Dataset-Version");
const snapshot = await response.json();
console.log(`Exported ${snapshot.count} institutions at dataset version ${version}`);
```

## Licensing reminder

Code in this repository is licensed under the MIT License. Original compiled dataset tables are released under CC BY 4.0 subject to individual source notices documented in [DATA_POLICY.md](../DATA_POLICY.md).
