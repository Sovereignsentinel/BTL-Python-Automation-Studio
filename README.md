# BTL Python Automation Studio

A practical portfolio of Python automations for business data, public-web research, and recurring reporting.

**Owner:** BTL RECORDS PTY LTD  
**Development:** GitHub Codespaces  
**Language:** Python 3.12+

## Portfolio projects

| Project | Status | What it demonstrates |
|---|---|---|
| 01 — Data Cleaner | Built; expanded test coverage | CSV/Excel ingestion, column normalization, duplicate removal, email validation, rejected records, and audit summaries |
| 02 — Public Website Extractor | Built; expanded test coverage | Repeating-card extraction, CSS selectors, pagination, cross-page deduplication, throttling, and CSV/XLSX export |
| 03 — Monitoring & Reports | Planned | Snapshot comparison, change detection, and business reports |

## Project 01 — Data Cleaner

Cleans messy CSV or Excel files and produces normalized output, an optional rejected-records file, and a JSON processing summary.

```bash
python 01-data-cleaner/cleaner.py sample-data/messy_customers.csv --output-dir output --validate-email
```

Supported input: CSV, XLSX, XLS. Output: CSV or XLSX. Use `--output-format xlsx` or `--output-format csv` to override the default. If the source has a differently named email field, specify it with `--email-column contact_email` (use the normalized snake_case column name).

## Project 02 — Public Website Data Extractor

Extracts multiple repeated records from publicly accessible HTML pages. Supports CSS selectors scoped to each card, optional pagination, cross-page deduplication, request delays, and CSV/XLSX output.

See [Project 02 instructions](02-website-scraper/README.md) for a complete example.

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

1. Verify Projects 01 and 02 with the full test suite and sample runs.
2. Build Project 03 monitoring and report generation.
3. Publish concise demos and service descriptions after all projects are tested.

## License

MIT. See [LICENSE](LICENSE).
