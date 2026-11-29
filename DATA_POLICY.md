# Data licensing, provenance, and quality policy

## Licensing separation

African Universities API separates software licensing from dataset licensing:

- **Software codebase**: Licensed under the [MIT License](LICENSE).
- **Original compiled project datasets**: Where legally permitted, original institutional metadata compiled and curated by project contributors is published under **CC BY 4.0** (Creative Commons Attribution 4.0 International) with attribution to African Universities API and underlying regulatory sources.
- **Third-party datasets and official registers**: External datasets are never relicensed without permission. Every external source recorded in `data/sources/` documents its original publisher, URL, license or reuse terms, access date, and redistribution constraints.

## Source hierarchy

When verifying institutional facts, contributors and maintainers prioritize sources in this strict order:

1. National higher-education regulatory authorities and accreditation councils.
2. Official national government ministries and statutory registers.
3. Official institutional websites and published charters.
4. Official government publications and institutional annual reports.
5. Trusted international education reference datasets (used for discovery and cross-checking only; never overriding a current national regulator).
6. Community-submitted reports (never treated as official verification on their own).

## Verification states vs accreditation statuses

Data quality states and regulatory accreditation statuses are modeled independently and must never be conflated:

- **Data verification states (`verification_status`)**: `verified`, `partially_verified`, `unverified`, `disputed`, `inactive`.
- **Evidence classifications (`evidence_level`)**: `official_regulator`, `official_institution`, `government_publication`, `trusted_secondary_source`, `community_submission`.
- **Accreditation statuses**: `accredited`, `provisionally_accredited`, `registered`, `recognised`, `suspended`, `revoked`, `expired`, `not_verified`, `unknown`. National regulator terminology is preserved alongside normalized classifications.

## Accuracy rules

- Never fabricate institutional records, domains, geographic coordinates, founding years, or accreditation records.
- Never claim current accreditation solely from an undated or historical secondary list; expose validity dates or explicitly note when validity dates are unavailable.
- Never treat an academic-looking domain suffix (such as `.ac.ug` or `.edu.ng`) or successful DNS/HTTPS resolution as proof of official institutional ownership or student enrollment status.
- Never insert synthetic placeholder institutions to claim coverage for a country.

## Corrections and removal requests

Institutions, regulators, researchers, and developers may request factual corrections by opening a Data Correction issue with supporting authoritative links. Verified corrections are logged in the change audit trail so consumers can track updates through `/api/v1/changes`.
