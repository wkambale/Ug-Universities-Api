# Kenya country data pack (KE)

## Regulatory authorities

- **Commission for University Education (CUE)**: Statutory body overseeing university charters, constituent colleges, and Letters of Interim Authority (`https://www.cue.or.ke/`).
- **Ministry of Education (MoE)**: National ministry responsible for education policy (`https://www.education.go.ke/`).

## Official data sources

- `ke_cue_register`: CUE Status of Universities in Kenya Register (`https://www.cue.or.ke/`).
- `ke_official_websites`: Official institutional portals for listed Kenyan universities.

## Collection methodology

This Phase 2 starter pack records 6 established Kenyan chartered universities with permanent `AUA-KE` identifiers, official website domains, and main campus locations. Every record is marked `verification_status: "partially_verified"` with `accreditation[0].status: "not_verified"` and `domains[0].verification_status: "unverified"` until individual CUE charter publication dates and technical domain ownership checks are reconciled.

## Known data limitations and missing-record report

1. **Partial national coverage**: Only 6 flagship universities are currently included. Remaining CUE-chartered public and private universities, constituent university colleges, specialized degree-awarding institutions, and Letters of Interim Authority holders are tracked for future ingestion.
2. **Accreditation dates pending**: Charter grant dates and active accreditation snapshots have not yet been transcribed from CUE publications.
3. **Coordinates and branch campuses omitted**: Main campus latitude and longitude coordinates and regional campuses are intentionally omitted until verified from authoritative geographic or institutional sources.

## Last review date

2026-11-29

## Contributing updates

Submit additional Kenyan institutions or CUE accreditation citations using the Country Data Pack or Institution Submission templates, then validate locally with `python scripts/validate_data.py`.
