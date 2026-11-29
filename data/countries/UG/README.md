# Uganda country data pack (UG)

## Regulatory authorities

- **National Council for Higher Education (NCHE)**: Statutory higher-education regulator responsible for university charters, provisional licenses, and academic accreditation (`https://unche.or.ug/`).
- **Ministry of Education and Sports (MoES)**: National ministry overseeing higher-education policy (`https://www.education.go.ug/`).

## Official data sources

- `ug_nche_register`: NCHE Accredited Institutions Register (`https://unche.or.ug/`).
- `ug_baseline_dataset`: Baseline 47-institution directory migrated from `uganda-universities-domains.json` (`CC BY 4.0`).

## Collection methodology

All 47 records from the legacy Uganda baseline file were migrated deterministically into `institutions.json`, assigned permanent identifiers (`AUA-UG-000001` through `AUA-UG-000047`), normalized for domains and URL slugs, and linked to `sources.json`. Ownership (`public` or `private`) is separated from `institution_type` (`university`).

Because the legacy dataset did not record NCHE charter dates, provisional license expiry dates, or official domain verification timestamps, every migrated entry is explicitly marked:

- `verification_status`: `partially_verified`
- `evidence_level`: `community_submission`
- `accreditation[0].status`: `not_verified`

No accreditation statuses, charter dates, or domain ownership verifications have been fabricated.

## Known data limitations and missing-record report

1. **Accreditation reconciliation pending**: Individual public university Acts of Parliament, private university charters, and provisional licenses must be verified one by one against current NCHE publications before upgrading records to `verification_status: "verified"`.
2. **HTTPS web pages**: Legacy `web_pages` URLs use `http://` and require per-institution verification before updating to `https://`.
3. **Multi-campus coverage**: Institutions operating regional campuses (such as Makerere University, Kyambogo University, Uganda Christian University, and Kampala International University) currently list only their main campus.
4. **Coordinate review**: Baseline coordinates should be audited against verified campus locations (for example, All Saints University lists `city: "Lira"` with coordinates near Kampala).
5. **Newly licensed institutions**: Ugandan universities and tertiary degree-awarding institutions licensed by NCHE after the legacy baseline compilation are not yet included and should be submitted via the Institution Submission issue template with NCHE citations.

## Last review date

2026-11-29

## Contributing updates

Open a pull request updating `data/countries/UG/institutions.json` and `data/countries/UG/sources.json` with an official NCHE or institutional reference URL and access date, then run `pytest tests/test_uganda_datapack.py -v`.
