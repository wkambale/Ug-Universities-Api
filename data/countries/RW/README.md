# Rwanda country data pack (RW)

## Regulatory authorities

- **Higher Education Council (HEC)**: Statutory authority overseeing higher education quality assurance and institutional accreditation (`https://www.hec.gov.rw/`).
- **Ministry of Education (MINEDUC)**: National ministry responsible for education policy (`https://www.mineduc.gov.rw/`).

## Official data sources

- `rw_hec_register`: HEC Accredited Higher Learning Institutions Register (`https://www.hec.gov.rw/`).
- `rw_official_websites`: Official institutional portals for listed Rwandan higher learning institutions.

## Collection methodology

This Phase 2 starter pack records 4 core public and private higher learning institutions in Rwanda with permanent `AUA-RW` identifiers, official domains, and primary campus locations. Records carry `verification_status: "partially_verified"`, `domains[0].verification_status: "unverified"`, and `accreditation[0].status: "not_verified"` until individual HEC accreditation records are reconciled.

## Known data limitations and missing-record report

1. **Partial national coverage**: Additional private universities, specialized institutes, and constituent colleges of the University of Rwanda and Rwanda Polytechnic are not yet ingested.
2. **Accreditation reconciliation pending**: Individual HEC accreditation dates and status changes require direct transcription from HEC publications.
3. **Coordinates omitted**: Campus latitude and longitude coordinates are omitted until verified against authoritative geographic records.

## Last review date

2026-11-29

## Contributing updates

Submit additional Rwandan institutions or HEC accreditation citations via pull request, then validate locally with `python scripts/validate_data.py`.
