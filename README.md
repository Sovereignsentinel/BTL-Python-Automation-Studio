# BTL Python Automation Studio

A practical portfolio of Python automations for business data, public-web research, and recurring reporting.

**Owner:** BTL RECORDS PTY LTD  
**Development:** GitHub Codespaces  
**Language:** Python 3.12+

## Portfolio projects

| Project | Status | What it demonstrates |
|---|---|---|
| 01 — Data Cleaner | Built; tests passed in Codespaces | CSV/Excel ingestion, normalization, duplicate removal, validation, and audit summaries |
| 02 — Public Website Extractor | Built; awaiting Codespaces tests | CSS-selector extraction, pagination, deduplication, request throttling, and CSV export |
| 03 — Monitoring & Reports | Planned | Snapshot comparison, change detection, and business reports |

## Project 01 — Data Cleaner

Cleans messy CSV or Excel files and produces normalized output, a rejected-records file when email validation is enabled, and a JSON processing summary.

```bash
python 01-data-cleaner/cleaner.py sample-data/messy_customers.csv --output-dir output --validate-email
```

Supported input: CSV, XLSX, XLS. Output format follows the input extension (CSV or XLSX).

## Project 02 — Public Website Data Extractor

Extracts selected fields from publicly accessible HTML pages. It supports CSS selectors, optional next-page navigation, duplicate-record removal, configurable page limits, request delays, and CSV output.

See [Project 02 instructions](02-website-scraper/README.md) for the complete command and options.

## Run tests in Codespaces

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

## Project principles

- Use synthetic sample data only; never commit client or personal data.
- Respect website terms, robots.txt policies, rate limits, and applicable privacy laws.
- Do not bypass logins, paywalls, CAPTCHAs, rate limits, or other access controls.
- Keep scripts reproducible, documented, and testable.

## Roadmap

1. Complete Project 02 testing and refine it.
2. Build Project 03 monitoring and report generation.
3. Publish concise demos and service descriptions after all projects are tested.

## License

MIT. See [LICENSE](LICENSE).
