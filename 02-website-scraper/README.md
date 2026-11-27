# Project 02 — Public Website Data Extractor

A configurable command-line scraper for publicly accessible HTML pages. It extracts **multiple repeated records per page**, follows optional pagination, removes duplicate records across pages, and exports CSV or Excel.

## Setup

From the repository root:

```bash
python -m pip install -r requirements.txt
```

## Example: extract every product card

This example targets the public Books to Scrape demo site:

```bash
python 02-website-scraper/scraper.py https://books.toscrape.com/ \
  --item-selector 'article.product_pod' \
  --field 'title=h3 a' \
  --field 'price=.price_color' \
  --field 'availability=.availability' \
  --next-page 'li.next a' \
  --max-pages 3 \
  --delay 1.5 \
  --output output/books_sample.xlsx
```

- `--item-selector` identifies each repeated card or record.
- Each `--field NAME=CSS_SELECTOR` is evaluated inside each matching item.
- `--next-page` optionally identifies the next-page link.
- `--max-pages` limits the number of pages visited.
- `--delay` controls the wait between pages (minimum one second).
- `--output` accepts `.csv` or `.xlsx`.
- Every record includes its source page URL.

Without `--item-selector`, the tool runs in page-level mode and returns one row per page.

## Safety and responsible use

- Use only publicly accessible pages you are authorised to collect.
- Read and follow the website's terms and robots.txt policy.
- Keep the delay at one second or more; use a longer delay when the site requests it.
- Collect only data needed for a legitimate purpose; avoid personal or sensitive data.
- Do not bypass logins, paywalls, CAPTCHAs, rate limits, or other access controls.
- Stop if the site owner objects or the server returns repeated errors.

The tool does not attempt to evade access controls. Always confirm that your intended use is lawful and permitted.
