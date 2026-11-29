# Country data pack onboarding guide

This guide describes how community maintainers and contributors onboard a new African country from `not_started` or `source_mapped` into a verified, queryable country data pack.

## Coverage lifecycle

Every African country in `data/countries.json` tracks one of four coverage states derived directly from actual source registers and ingested records:

| Coverage state | Meaning | Required artifacts |
| --- | --- | --- |
| `not_started` | Country is present in the 54-state reference list with no mapped regulatory source yet | Entry in `data/countries.json` |
| `source_mapped` | National higher education authority and official source URLs are documented with zero placeholder institutions | `data/sources/countries/{CC}.json` |
| `partial` | Verified starter or partial subset of institutions has been ingested with explicit known gaps | `data/sources/countries/{CC}.json` plus `data/countries/{CC}/` |
| `published` | Complete baseline national register has been ingested and reconciled against official sources | `data/sources/countries/{CC}.json` plus `data/countries/{CC}/` |

Never fabricate placeholder institutions to move a country out of `source_mapped`.

## Step 1: Verify the country source register

Check whether `data/sources/countries/{CC}.json` already exists for the ISO 3166-1 alpha-2 country code (`{CC}`). If not, create it using the `CountrySourceRegister` schema:

1. Identify every statutory higher education regulator, accreditation agency, or ministry for the country.
2. Record exact official names, abbreviations, authority types, and verified `https://` or `http://` URLs. Leave `website` as `null` when no stable official portal exists.
3. Document collection methodology and known limitations clearly.
4. Set `coverage_status` to `source_mapped` until source-backed institutions are added.

## Step 2: Create the country data pack directory

Create `data/countries/{CC}/` with four required files:

- `metadata.json`: Dataset version (semantic versioning), `last_updated` date (`YYYY-MM-DD`), `coverage_status` (`partial` or `published`), exact `institution_count`, license (`CC BY 4.0` for original compiled records), and summary notes.
- `sources.json`: Array of source entries (`source_key`, `source_type`, `source_name`, `source_url`, `publisher`, `accessed_at`, `license`, `notes`).
- `institutions.json`: Array of `InstitutionPackEntry` objects with permanent `AUA-{CC}-NNNNNN` identifiers and globally unique lowercase slugs ending in `-{cc}`.
- `README.md`: Documentation covering regulatory authorities, official data sources, collection methodology, known data limitations and missing-record report, last review date, and contribution steps.

## Step 3: Apply strict provenance and verification rules

Follow `DATA_POLICY.md` for every institution entry:

- Assign sequential permanent identifiers starting at `AUA-{CC}-000001`. Never reuse a retired identifier.
- Separate `institution_type` (`university`, `polytechnic`, `university_college`, `technical_university`, `college_of_higher_education`, `specialised_higher_education_institution`) from `ownership` (`public`, `private`, `religious`, `military`, `other`, `unknown`).
- Reference at least one `source_key` from `sources.json` on every `verified` or `partially_verified` institution.
- Keep `accreditation[].status` as `not_verified` until direct verification against the national authority register is completed, and link `authority_key` to an authority defined in `data/sources/countries/{CC}.json`.
- Keep `domains[].verification_status` as `unverified` unless official domain ownership is verified through authoritative evidence; do not infer ownership from `.ac.*` or `.edu.*` extensions alone.
- Leave `latitude` and `longitude` omitted when verified campus coordinates are unavailable.

## Step 4: Validate and test locally

Run the offline validator, ingestion test suite, and editorial hygiene checks before opening a pull request:

```bash
python scripts/validate_data.py
pytest tests/ingestion/ tests/test_repo_invariants.py -v
```

Fix every validation error reported by `scripts/validate_data.py` (duplicate identifiers, unknown `source_key`, contradictory primary domains, or mismatched `institution_count`) and inspect any flagged duplicate review candidates.

## Step 5: Open a pull request

1. Use the `Country data pack` issue template or reference an open country issue in your pull request description.
2. Include retrieval dates and direct links to official regulatory lists in the pull request summary.
3. Confirm all GitHub Actions CI checks pass, including offline schema validation and PostgreSQL idempotent ingestion.
