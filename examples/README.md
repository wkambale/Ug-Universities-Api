# Standalone example applications

These small, self-contained examples demonstrate common African Universities API integrations without adding dependencies to the core API server or Docker image.

| Example | Language | Demonstrates |
| --- | --- | --- |
| [university-search/search_cli.py](university-search/search_cli.py) | Python | Searching institutions by name, abbreviation, or country |
| [email-domain-lookup/verify_domain.py](email-domain-lookup/verify_domain.py) | Python | Institutional email domain matching with non-affiliation disclaimer |
| [university-map/index.html](university-map/index.html) | HTML and JavaScript | Campus map visualization with safe DOM popups |
| [country-stats/coverage_report.py](country-stats/coverage_report.py) | Python | Continental country coverage and verification summary |
| [scholarship-selector/selector.mjs](scholarship-selector/selector.mjs) | JavaScript (Node 18+) | Country-filtered university selector and email domain check |

## Running Python examples

```bash
export AUA_BASE_URL="http://127.0.0.1:8000"
python examples/university-search/search_cli.py makerere
python examples/email-domain-lookup/verify_domain.py applicant@students.uonbi.ac.ke
python examples/country-stats/coverage_report.py
```

## Running the Node example

```bash
AUA_BASE_URL="http://127.0.0.1:8000" node examples/scholarship-selector/selector.mjs UG
```
