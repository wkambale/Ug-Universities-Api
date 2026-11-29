# Ethiopia country data pack (ET)

## Regulatory authorities

- **Education and Training Authority (ETA)**: Federal accreditation and quality assurance authority for higher education institutions (`https://neta.gov.et/`).
- **Ministry of Education (MoE)**: Federal ministry overseeing public university governance and higher education policy (`https://moe.gov.et/`).

## Official data sources

- `et_eta_register`: ETA Accredited Higher Education Institutions Register (`https://neta.gov.et/`).
- `et_official_websites`: Official institutional portals for listed Ethiopian federal universities.

## Collection methodology

This Phase 2 starter pack records 5 established Ethiopian federal public universities with permanent `AUA-ET` identifiers, official website domains, and main campus locations. Records carry `verification_status: "partially_verified"`, `domains[0].verification_status: "unverified"`, and `accreditation[0].status: "not_verified"` until individual ETA accreditation records and Ministry of Education listings are reconciled.

## Known data limitations and missing-record report

1. **Partial national coverage**: More than 40 additional federal public universities and ETA-accredited private university colleges are tracked for future ingestion.
2. **Accreditation reconciliation pending**: Individual ETA accreditation statuses and validity dates have not yet been transcribed.
3. **Coordinates and multi-campus structures omitted**: Campus coordinates and constituent campuses are omitted until verified against official sources.

## Last review date

2026-11-29

## Contributing updates

Submit additional Ethiopian universities or ETA accreditation citations via pull request, then validate locally with `python scripts/validate_data.py`.
