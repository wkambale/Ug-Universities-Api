# Tanzania country data pack (TZ)

## Regulatory authorities

- **Tanzania Commission for Universities (TCU)**: Statutory body governing university registration, charters, and quality assurance (`https://www.tcu.go.tz/`).
- **Ministry of Education, Science and Technology (MoEST)**: National ministry overseeing higher-education policy (`https://www.moe.go.tz/`).

## Official data sources

- `tz_tcu_register`: TCU Universities Registered in Tanzania Register (`https://www.tcu.go.tz/`).
- `tz_official_websites`: Official institutional portals for listed Tanzanian public universities.

## Collection methodology

This Phase 2 starter pack records 5 established Tanzanian public universities with permanent `AUA-TZ` identifiers, official website domains, and main campus locations. All entries carry `verification_status: "partially_verified"`, `domains[0].verification_status: "unverified"`, and `accreditation[0].status: "not_verified"` until individual TCU charter dates and current registration records are reconciled.

## Known data limitations and missing-record report

1. **Partial national coverage**: Only 5 public universities are currently included. Remaining public universities, private universities, university colleges, and university centres listed by TCU are tracked for future ingestion.
2. **Accreditation dates pending**: Individual TCU charter dates and certificate references are not yet transcribed.
3. **Coordinates and regional campuses omitted**: Latitude, longitude, and constituent college campuses are omitted until verified against authoritative records.

## Last review date

2026-11-29

## Contributing updates

Submit additional Tanzanian universities or TCU accreditation updates via pull request citing official TCU lists, then validate with `python scripts/validate_data.py`.
