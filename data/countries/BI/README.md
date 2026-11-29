# Burundi country data pack (BI)

## Regulatory authorities

- **Commission Nationale de l'Enseignement Superieur (CNES)**: National higher education commission overseeing institutional recognition and evaluation (`http://www.cnes-burundi.bi/`).
- **Ministere de l'Education Nationale et de la Recherche Scientifique (MENRS)**: National ministry overseeing higher education (`https://mesrs.gov.bi/`).

## Official data sources

- `bi_cnes_register`: CNES Higher Education Institutions Registry (`http://www.cnes-burundi.bi/`).
- `bi_official_websites`: Official institutional portals for listed Burundian universities.

## Collection methodology

This Phase 2 starter pack records 3 established universities in Burundi with permanent `AUA-BI` identifiers, official website domains, French and English alternative names, and main campus cities. Records carry `verification_status: "partially_verified"`, `domains[0].verification_status: "unverified"`, and `accreditation[0].status: "not_verified"` until individual CNES and MENRS decrees are reconciled.

## Known data limitations and missing-record report

1. **Partial national coverage**: Additional public institutes and private universities recognized by CNES and MENRS are not yet ingested.
2. **Accreditation decrees pending**: Ministerial authorization dates and CNES accreditation decisions have not yet been transcribed.
3. **Coordinates and secondary campuses omitted**: Latitude, longitude, and branch campus locations are omitted until verified.

## Last review date

2026-11-29

## Contributing updates

Submit additional Burundian universities or CNES and MENRS references via pull request, then validate locally with `python scripts/validate_data.py`.
