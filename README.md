# BTL Python Automation Studio

A reproducible portfolio of Python automations for business data, authorised public-web research, and recurring reporting.

**Owner:** BTL RECORDS PTY LTD  
**Runtime:** Python 3.12+  
**Development:** GitHub Codespaces

## Portfolio

| Project | Purpose | Release status |
|---|---|---|
| 01 — Data Cleaner | CSV/Excel cleaning with reconciled row counts and rejected-row reporting | Hardening branch; expanded tests |
| 02 — Public Website Extractor | Authorised public HTML extraction with conservative network controls | Hardening branch; expanded tests |
| 03 — Monitoring & Reports | Planned: scheduled checks, snapshots, change detection and customer reports | Not started |

## Setup

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

Run commands from the repository root.

## Project 01 — Data Cleaner

```bash
python 01-data-cleaner/cleaner.py sample-data/messy_customers.csv --output-dir output --validate-email
```

Outputs: cleaned CSV, rejected CSV and JSON summary. Input is read-only. Exact duplicate removal is **off by default** to avoid silently discarding legitimate repeated transactions or contacts. Enable it deliberately with `--deduplicate`. Email validation is a syntax check, not mailbox verification. Formula-like text is escaped in exports. Existing output files are not overwritten unless `--overwrite` is supplied.

Useful options: `--email-column "Contact Email"`, `--output-format xlsx`, `--deduplicate`, and `--overwrite`.

## Project 02 — Public Website Extractor

```bash
python 02-website-scraper/scraper.py https://books.toscrape.com/ \
  --item-selector 'article.product_pod' --field 'title=h3 a' \
  --field 'price=.price_color' --field 'availability=.availability' \
  --next-page 'li.next a' --max-pages 3 --delay 1.5 \
  --output output/books_sample.xlsx
```

The scraper limits page count, request time, response size and redirects. It blocks non-public DNS destinations and cross-domain pagination/redirects by default. It does not bypass authentication, paywalls, CAPTCHAs, rate limits or other access controls. It does not automatically enforce robots.txt; operators must check site rules and terms. DNS validation is a defensive layer, not a substitute for network-level egress controls in a hosted multi-customer service.

## Data handling and security

- Use synthetic examples in this public repository. Never commit customer files, personal data, credentials, cookies, API keys or session tokens.
- Store secrets in a hosting platform secret manager/environment settings; never pass them as command-line arguments or write them to logs.
- Restrict access to customer uploads and reports; define retention/deletion periods before accepting production data.
- Obtain permission for website collection, minimise fields and avoid sensitive/personal data unless there is a lawful basis and explicit scope.
- Use a separate output directory per customer/job. Do not reuse shared writable paths.
- Review website terms, robots.txt, privacy obligations and rate limits. Stop if access is denied or the site owner objects.

## Reproducibility and examples

- Synthetic input: `sample-data/messy_customers.csv`
- Illustrative reconciliation: `sample-data/expected_cleaning_summary.json`
- Automated tests: `tests/`
- Run tests: `python -m pytest -v`

The sample summary is illustrative; generated timestamps and local paths are intentionally excluded.

## Release checklist

Before selling either project as a managed service, run the suite in a clean environment, execute sample commands, inspect generated CSV/XLSX files, verify row reconciliation and test with a customer-approved fixture. For production hosting, add authenticated uploads, tenant isolation, encrypted storage, retention controls, audit logging with redaction, backup/restore tests, egress filtering and operational monitoring.

## License

MIT. See [LICENSE](LICENSE).
