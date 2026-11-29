# Project 02 — Public Website Data Extractor

A configurable command-line tool for collecting records from authorised public HTML pages. It extracts repeated cards, supports same-domain pagination, and exports CSV/XLSX.

## Setup

```bash
python -m pip install -r requirements.txt
```

## Example

```bash
python 02-website-scraper/scraper.py https://books.toscrape.com/ \
  --item-selector 'article.product_pod' \
  --field 'title=h3 a' --field 'price=.price_color' \
  --field 'availability=.availability' \
  --next-page 'li.next a' --max-pages 3 --delay 1.5 \
  --output output/books_sample.xlsx
```

- `--item-selector`: CSS selector for each repeated card.
- `--field NAME=CSS_SELECTOR`: field selector scoped inside each card.
- `--next-page`: selector for a same-domain next-page link.
- `--max-pages`: maximum pages, 1–100.
- `--delay`: wait between pages, at least one second.
- `--timeout`: per-request timeout, 1–120 seconds.
- `--output`: CSV or XLSX destination.
- `--overwrite`: explicitly allow replacing an existing output.

Each record includes its source page URL. Identical-looking records are retained because selected fields may not uniquely identify a real-world record.

## Safety controls and limits

- Only HTTP/HTTPS URLs on standard ports are accepted; embedded URL credentials are rejected.
- DNS answers must be globally routable; localhost/private destinations are rejected.
- Redirects are followed manually, limited, and constrained to the starting hostname.
- Pagination is constrained to the starting hostname.
- Response size is capped at 5 MB and page count at 100.
- Spreadsheet formula-like text is escaped in exports.
- Empty extraction is treated as an error, not a successful blank report.
- Existing output files are not overwritten unless `--overwrite` is supplied.

## Responsible use

Use only websites and data you are authorised to access. Review site terms, robots.txt policy, privacy requirements and rate limits before collection. The script does not automatically enforce robots.txt and does not bypass logins, paywalls, CAPTCHAs, rate limits or other access controls. Avoid personal/sensitive data unless the collection is lawful, necessary and explicitly scoped. Stop if access is denied or the site owner objects.

DNS checks are a defence-in-depth measure, not a complete SSRF boundary: DNS rebinding remains a risk when a client resolves the hostname again during connection. Hosted multi-customer deployments require network-level outbound filtering and a customer-approved hostname allowlist.
