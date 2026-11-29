# Geographic queries

Geographic endpoints expose verified WGS84 campus and institution coordinates for maps, campus directories, and location-based discovery. Campuses without verified coordinates are omitted from coordinate responses rather than assigned guessed points.

## Institution coordinates (`GET /api/v1/geo/institutions`)

Returns primary campus coordinates for active institutions with recorded latitude and longitude (optionally filtered by ISO alpha-2 `country`):

```bash
curl -sS "http://127.0.0.1:8000/api/v1/geo/institutions?country=UG"
```

## Campus coordinates (`GET /api/v1/geo/campuses`)

Returns all active campuses with verified coordinates, filterable by `country` and `city`:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/geo/campuses?country=UG&city=Kampala"
```

## Nearby radius search (`GET /api/v1/geo/nearby`)

Find campuses within `radius_km` kilometers of a WGS84 point using a bounding-box prefilter and exact Haversine distance calculation sorted nearest-first:

| Parameter | Constraints | Default |
| --- | --- | --- |
| `lat` | `-90.0 <= lat <= 90.0` (required) | None |
| `lng` | `-180.0 <= lng <= 180.0` (required) | None |
| `radius_km` | `0.1 <= radius_km <= 500.0` | `25.0` |
| `limit` | `1 <= limit <= 100` | `20` |

### cURL example

```bash
curl -sS "http://127.0.0.1:8000/api/v1/geo/nearby?lat=0.3350&lng=32.5680&radius_km=15&limit=5"
```

### Python example

```python
import httpx

response = httpx.get(
    "http://127.0.0.1:8000/api/v1/geo/nearby",
    params={"lat": 0.3350, "lng": 32.5680, "radius_km": 15, "limit": 5},
    timeout=10.0,
)
response.raise_for_status()
for hit in response.json()["data"]:
    print(f"{hit['institution_name']} ({hit['campus_name']}): {hit['distance_km']} km")
```

### JavaScript example

```javascript
const params = new URLSearchParams({
  lat: "0.3350",
  lng: "32.5680",
  radius_km: "15",
  limit: "5",
});
const res = await fetch(`http://127.0.0.1:8000/api/v1/geo/nearby?${params.toString()}`);
if (!res.ok) throw new Error(`HTTP ${res.status}`);
const { data } = await res.json();
console.log(data.map((item) => `${item.institution_name} (${item.distance_km} km)`));
```
