# African Universities API developer documentation

African Universities API is an open-data REST API providing verified and source-backed higher education institutional data across Africa. The platform assigns permanent institutional identifiers (`AUA-{CC}-NNNNNN`), tracks multi-campus locations, exposes institutional email domain lookup, preserves national accreditation terminology, and publishes reproducible JSON and CSV datasets.

## Documentation sitemap

### Getting started

- [Quickstart](quickstart.md): Make your first request in under five minutes using cURL, Python, or JavaScript.
- [Authentication and rate limits](authentication-and-rate-limits.md): Public read access, bearer-token admin endpoints, payload limits, and sliding-window rate limits.
- [Error handling](error-handling.md): Standard error envelopes, HTTP status codes, and retry behavior.

### Core API capabilities

- [API reference](api-reference.md): Complete route index and query parameters aligned with the live OpenAPI 3.1 schema.
- [Search and filtering](search-and-filtering.md): Paginated filtering, sorting, and accent-insensitive institutional search.
- [Domain lookup](domain-lookup.md): Institutional domain intelligence, match types, evidence, and non-affiliation boundaries.
- [Accreditation data](accreditation.md): National higher education regulators, statuses, and historical preservation.
- [Geographic queries](geographic-queries.md): Institution and campus coordinate feeds plus Haversine nearby search.
- [Bulk downloads](bulk-downloads.md): Versioned continental and country-level JSON and formula-safe CSV exports.

### Data quality, versioning, and ecosystem

- [Data provenance and verification](data-provenance.md): Evidence tiers, verification states, change feeds, and review workflows.
- [Versioning and compatibility](versioning.md): API stability policy, dataset semantic versions, and legacy route compatibility.
- [Legacy migration guide](migration-guide.md): Moving integrations from `/api/v1/universities/` to `/api/v1/institutions`.
- [SDK guides](sdk-guides.md): Client patterns for Python and JavaScript or TypeScript applications.
- [Country data pack onboarding](country-onboarding.md): Adding new African country registers and verified data packs.
- [Architecture audit](architecture-audit.md): Baseline platform architecture and canonical schema design.
- [Deployment guide](deployment.md): Deploying on Google Cloud Run with Cloud SQL and Secret Manager.
- [Operations runbook](operations-runbook.md): Monitoring, backups, restore verification, token rotation, and incident response.

## Governance and project policies

- [Contributing guide](../CONTRIBUTING.md)
- [Data policy and licensing](../DATA_POLICY.md)
- [Project governance](../GOVERNANCE.md)
- [Code of conduct](../CODE_OF_CONDUCT.md)
- [Security policy](../SECURITY.md)
