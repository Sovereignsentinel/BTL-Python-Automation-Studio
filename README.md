# BTL Python Automation Studio

A practical portfolio of Python automations for business data, public-web research, and recurring reporting.

**Owner:** BTL RECORDS PTY LTD  
**Development:** GitHub Codespaces  
**Language:** Python 3.12

## Portfolio projects

| Project | Status | What it demonstrates |
|---|---|---|
| 01 — Data Cleaner | In progress | CSV/Excel ingestion, normalization, duplicate removal, validation, and audit summaries |
| 02 — Public Website Extractor | Planned | Respectful extraction of publicly accessible pages with throttling and structured exports |
| 03 — Monitoring & Reports | Planned | Snapshot comparison, change detection, and scheduled business reports |

## Project 01 — Data Cleaner

Cleans messy CSV or Excel files and produces a normalized output, a rejected-records file when email validation is enabled, and a JSON processing summary.

### Run in Codespaces

Open the repository, select **Code → Codespaces**, and create or reopen a codespace. The repository's dev-container configuration installs dependencies when the environment is created.

In the terminal:

```bash
python -m pip install -r requirements.txt
python -m pytest
python 01-data-cleaner/cleaner.py sample-data/messy_customers.csv --output-dir output --validate-email
```

Supported input: CSV, XLSX, XLS. Output format follows the input extension (CSV or XLSX).

### Generated files

- `output/messy_customers_cleaned.csv`
- `output/messy_customers_rejected.csv`
- `output/messy_customers_summary.json`

## Project principles

- Use synthetic sample data only; never commit client or personal data.
- Respect website terms, robots policies, rate limits, and applicable privacy laws.
- Do not bypass logins, paywalls, CAPTCHAs, or other access controls.
- Keep scripts reproducible, documented, and testable.

## Roadmap

1. Finish and test the Data Cleaner.
2. Add configurable public-page extraction with CSV/Excel export.
3. Add recurring monitoring and report generation.
4. Publish concise demos and service descriptions after the projects are tested.

## License

MIT. See [LICENSE](LICENSE).
