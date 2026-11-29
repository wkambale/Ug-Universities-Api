# Project governance

African Universities API is maintained as open higher-education data infrastructure. This document defines decision-making roles, data review standards, and dispute resolution procedures.

## Roles and responsibilities

### Core maintainers

Core maintainers oversee API architecture, database migrations, security controls, release management, and final approval of pull requests.

- Maintain backwards compatibility across `/api/v1/` endpoints.
- Enforce automated CI, security, and data-integrity gates.
- Protect production infrastructure and secrets; community contributors are never granted direct production database credentials.

### Country maintainers

Country maintainers steward national datasets under `data/countries/{CC}/` and regulatory source registers under `data/sources/countries/{CC}.json`.

- Track publications from national higher-education councils, accreditation agencies, and relevant ministries.
- Review community pull requests affecting institutions in their country.
- Verify institutional domains, campus coordinates, official names, and source citations before approving `verified` status.

### Contributors

Anyone may open issues or pull requests proposing software improvements, dataset additions, or factual corrections accompanied by traceable source evidence.

## Review requirements for sensitive changes

Automated CI validation is necessary but never sufficient to establish institutional recognition or accreditation. Explicit maintainer review is mandatory for:

- Accreditation status changes (chartered, accredited, provisionally accredited, suspended, revoked, or expired).
- Institution closures or reactivations.
- Institutional mergers, splits, or parent-child reassignments.
- Changes to official legal names or permanent `AUA-*` identifier mappings.
- Disputed domains or ownership reclassifications.

## Decision-making and dispute resolution

1. Technical and dataset proposals are discussed openly in GitHub issues or pull requests.
2. When conflicting sources exist for an institution, maintainers apply the source hierarchy defined in `DATA_POLICY.md` (national higher-education regulator over ministry register over institutional website over secondary datasets).
3. Records under active factual dispute are marked `verification_status: "disputed"` with explanatory source notes until resolved by authoritative documentation.
4. Maintainers document final decisions directly on the linked issue or pull request so the audit trail remains public.
