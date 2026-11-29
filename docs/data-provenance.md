# Data provenance and verification

African Universities API separates data presence from data verification. Every institutional record explicitly communicates how it was sourced, what has been verified, and what remains pending review.

## Evidence hierarchy

Records reference one of five ordered evidence tiers:

1. `official_regulator`: National higher education council, accreditation commission, or statutory register (for example NCHE, CUE, TCU, HEC, NUC, GTEC, CHE).
2. `official_institution`: Official university website, charter publication, or verified institutional registry.
3. `government_publication`: Official ministry gazette, education directory, or parliament act.
4. `trusted_secondary_source`: Recognized higher education directory used only for cross-checking and discovery.
5. `community_submission`: Contributor-supplied record with cited public references.

## Record verification states

| Status | Meaning |
| --- | --- |
| `verified` | Core institutional details and cited primary source have been reconciled |
| `partially_verified` | Record is source-backed, with specific attributes (such as charter dates or coordinates) still pending reconciliation |
| `unverified` | Record entered from initial sources and awaiting verification |
| `disputed` | Conflicting evidence exists and is under editorial investigation |
| `inactive` | Institution is closed, merged, or archived |

## Inspecting sources and change history

Retrieve the provenance sources linked to any institution:

```bash
curl -sS "http://127.0.0.1:8000/api/v1/institutions/AUA-UG-000028/sources"
```

Query the public change feed since a given date (`GET /api/v1/changes`):

```bash
curl -sS "http://127.0.0.1:8000/api/v1/changes?since=2026-11-01T00:00:00Z&page_size=20"
```

Python example checking sources and recent changes:

```python
import httpx

with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10.0) as client:
    sources = client.get("/api/v1/institutions/AUA-UG-000028/sources").json()["data"]
    changes = client.get("/api/v1/changes", params={"page_size": 10}).json()["data"]
    print(f"Sources: {len(sources)}, recent public changes: {len(changes)}")
```

Only entries flagged `is_public = true` appear in `/api/v1/changes`. Private contributor contacts and internal review discussions are never exposed through public routes.

## Submitting corrections

To report outdated domains, missing campuses, accreditation updates, or institutional mergers, use the repository issue templates documented in [CONTRIBUTING.md](../CONTRIBUTING.md) and [DATA_POLICY.md](../DATA_POLICY.md).
