# South Sudan country data pack (SS)

## Regulatory authorities

- **National Council for Higher Education (NCHE)**: Statutory higher education council overseeing institutional recognition (`https://www.mohest.gov.ss/`).
- **Ministry of Higher Education, Science and Technology (MoHEST)**: National ministry governing higher education in the Republic of South Sudan (`https://www.mohest.gov.ss/`).

## Official data sources

- `ss_mohest_register`: MoHEST Public and Private Higher Education Institutions Directory (`https://www.mohest.gov.ss/`).
- `ss_official_websites`: Official institutional portals for listed South Sudanese public universities.

## Collection methodology

This Phase 2 starter pack records 3 established national public universities in South Sudan with permanent `AUA-SS` identifiers, official domains, and primary campus cities. Records carry `verification_status: "partially_verified"`, `domains[0].verification_status: "unverified"`, and `accreditation[0].status: "not_verified"` until individual MoHEST and NCHE lists are formally reconciled.

## Known data limitations and missing-record report

1. **Partial national coverage**: Additional public universities (such as Dr. John Garang Memorial University of Science and Technology and Rumbek University) and private universities recognized by MoHEST and NCHE require formal verification before ingestion.
2. **Accreditation reconciliation pending**: Individual NCHE charter and recognition dates have not yet been transcribed.
3. **Coordinates and temporary relocation campuses omitted**: Campus coordinates and temporary branch sites are omitted until verified against official sources.

## Last review date

2026-11-29

## Contributing updates

Submit additional South Sudanese institutions with official MoHEST or NCHE references via pull request, then validate locally with `python scripts/validate_data.py`.
