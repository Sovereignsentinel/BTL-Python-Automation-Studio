# BTL Python Automation Studio

A monitorable web application bringing two independent Python automation engines together under one operator dashboard.

**Owner:** BTL RECORDS PTY LTD  
**Runtime:** Python 3.12+  
**Development:** GitHub Codespaces

## Application

The web dashboard provides:
- Separate Data Cleaner and Public Website Extractor workflows.
- Background job execution so a submitted task does not hold the browser request open. The in-process queue is bounded to 10 total active/waiting jobs and rejects overload.
- Live dashboard polling for queued, running, completed and failed jobs.
- SQLite-backed job history, timestamps, durations, result summaries and execution logs.
- Per-job output folders and controlled downloads.
- HTTP Basic Authentication for operator routes and CSRF tokens for form submissions.
- A public `/healthz` endpoint for hosting health checks.

This is the first single-operator application milestone. It is not yet a multi-tenant SaaS service or approved for unattended production workloads.

## Setup and run in Codespaces

Install dependencies and run the tests:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

Configure credentials before starting the app. Use your own strong values; do not commit them:

```bash
export APP_USERNAME="operator"
export APP_PASSWORD="replace-with-a-long-unique-password"
export APP_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
```

Start the web server:

```bash
flask --app app run --host 0.0.0.0 --port 5000
```

Open port 5000 in the Codespaces Ports panel. The browser will request the operator username and password.

For persistent storage, set `BTL_DATA_DIR` to a durable writable directory. The default is the local `instance/` directory. The database and per-job input/output files are stored there.

## Data Cleaner

Accepts CSV, XLSX and XLS uploads. Optional controls enable email syntax validation and exact-row deduplication. The job detail page provides the cleaned file, rejected rows when email validation is enabled, JSON summary, run duration and execution log.

## Public Website Extractor

Accepts a public HTTP/HTTPS URL, CSS selectors and a page limit. Provide one field per line using `name=CSS_SELECTOR`. Collection must be authorised. Review site terms, robots.txt, privacy obligations and rate limits. The scraper does not bypass authentication, paywalls, CAPTCHAs or access controls. The web dashboard requires an exact operator-managed hostname allowlist via `BTL_SCRAPER_ALLOWED_HOSTS` (comma-separated; no wildcard matching). An empty allowlist denies all dashboard scraping. DNS checks are not a complete SSRF boundary and remain vulnerable to DNS rebinding between validation and connection; hosted deployments must additionally enforce network-level egress restrictions that block loopback, private, link-local, metadata and other non-public destinations.

## Existing command-line tools

The original independent engines remain available:

```bash
python 01-data-cleaner/cleaner.py sample-data/messy_customers.csv --output-dir output --validate-email
```

```bash
python 02-website-scraper/scraper.py https://books.toscrape.com/ \
  --item-selector 'article.product_pod' --field 'title=h3 a' \
  --field 'price=.price_color' --field 'availability=.availability' \
  --next-page 'li.next a' --max-pages 3 --delay 1.5 \
  --output output/books_sample.xlsx
```

## Security and operational boundaries

- Configure non-empty application credentials and a strong secret key.
- Put the application behind HTTPS when accessed beyond a local development environment.
- The current login is single-operator HTTP Basic Authentication, not customer accounts or tenant isolation.
- Define retention and deletion policies before storing customer files.
- Add encrypted storage, backup/restore, rate limiting, structured redacted audit logs, a durable external queue and separately supervised workers before production. The current bounded executor is process-local: queued/running work can be lost on process restart or deployment.
- Do not commit customer data, personal data, credentials, cookies, API keys or session tokens.
- Use separate job directories; do not reuse customer output paths.

## Tests

```bash
python -m pytest -q
```

The web application tests cover health checks, authentication, dashboard rendering, job API access and invalid requests. End-to-end execution of both processing modules through the background worker must also be verified in Codespaces before deployment.

## License

MIT. See [LICENSE](LICENSE).
