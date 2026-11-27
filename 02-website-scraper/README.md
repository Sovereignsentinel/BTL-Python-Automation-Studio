# Project 02 — Public Website Data Extractor

A configurable command-line scraper for public HTML pages. Choose fields with CSS selectors, optionally follow a next-page link, remove duplicate records, and export to CSV.

## Setup

From the repository root:

```bash
python -m pip install -r requirements.txt
```

## Example

This example targets the public Books to Scrape demo site:

```bash
python 02-website-scraper/scraper.py https://books.toscrape.com/ \
  --field title="h3 a" \
  --field price=".price_color" \
  --field availability=".availability" \
  --next-page "li.next a" \
  --max-pages 3 \
  --delay 1.5 \
  --output output/books_sample.csv
```

Each `--field` takes `NAME=CSS_SELECTOR`. Repeat it for every field. The output always includes `source_url`.

## Safety and responsible use

- Use only publicly accessible pages you are authorised to collect.
- Read and follow the website's terms and robots.txt policy.
- Keep the delay at one second or more; use a longer delay when the site requests it.
- Collect only data needed for a legitimate purpose; avoid personal or sensitive data.
- Do not bypass logins, paywalls, CAPTCHAs, rate limits, or other access controls.
- Stop if the site owner objects or the server returns repeated errors.

The tool does not attempt to evade access controls. Always confirm that your intended use is lawful and permitted.
