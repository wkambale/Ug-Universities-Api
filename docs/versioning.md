# Versioning and compatibility

African Universities API separates API contract versions from dataset snapshot versions so consumers can rely on stable integrations while receiving continuous continental data updates.

## API versioning (`/api/v1/`)

- All canonical endpoints live under `/api/v1/`.
- Within `v1`, changes are additive: new optional response fields, new filter query parameters, and new routes may be added without removing or silently redefining existing fields.
- Breaking changes require a new URL version prefix (`/api/v2/`) and a documented migration window.

## Dataset semantic versioning

Each country data pack (`data/countries/{CC}/metadata.json`) and canonical export (`X-Dataset-Version` and `meta.dataset_version`) uses semantic versioning (`MAJOR.MINOR.PATCH`):

- `MAJOR`: Structural schema change in exported dataset files.
- `MINOR`: Addition of new country packs, institutions, campuses, or accreditation records.
- `PATCH`: Corrections to spelling, domains, coordinates, or provenance links without breaking existing identifiers.

## Permanent institutional identifiers

Every canonical institution receives a permanent identifier of the form `AUA-{ISO_ALPHA2}-{6_DIGIT_SEQ}` (for example `AUA-UG-000028` or `AUA-KE-000001`).

- Identifiers are never reassigned after closure or merger.
- Renamings record old names in `former_names`, preserving lookup via `/api/v1/resolve/{identifier}`.
- Mergers link predecessor institutions to their successor via `institution_mergers`.

## Legacy compatibility routes

All original `/api/v1/universities/*` and `/api/v1/stats/` routes remain operational and synchronized with canonical tables. See [migration-guide.md](migration-guide.md) for field mappings and step-by-step migration advice.
