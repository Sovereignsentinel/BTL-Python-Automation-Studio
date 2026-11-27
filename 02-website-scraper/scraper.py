"""Extract selected fields from publicly accessible web pages.

Use only on sites you are authorised to access. Respect terms, robots.txt,
privacy rules, and reasonable request rates. This tool does not bypass
authentication, paywalls, CAPTCHAs, or access controls.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


DEFAULT_USER_AGENT = "BTLPortfolioScraper/1.0 (respectful public-data research)"


def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL must be a complete http:// or https:// address.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed.")
    return url


def extract_page(session: requests.Session, url: str, fields: dict[str, str],
                 timeout: int) -> tuple[dict[str, str], BeautifulSoup]:
    response = session.get(url, timeout=timeout)
    response.raise_for_status()
    content_type = response.headers.get("Content-Type", "").lower()
    if "html" not in content_type:
        raise ValueError(f"Expected an HTML page, received {content_type or 'unknown content type'}.")
    soup = BeautifulSoup(response.text, "html.parser")
    row = {"source_url": response.url}
    for name, selector in fields.items():
        element = soup.select_one(selector)
        row[name] = element.get_text(" ", strip=True) if element else ""
    return row, soup


def scrape(start_url: str, fields: dict[str, str], next_selector: str | None = None,
           max_pages: int = 1, delay: float = 1.5, timeout: int = 20,
           user_agent: str = DEFAULT_USER_AGENT) -> list[dict[str, str]]:
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1.")
    if delay < 1:
        raise ValueError("delay must be at least 1 second.")
    current_url = validate_url(start_url)
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    results: list[dict[str, str]] = []
    seen_pages: set[str] = set()
    seen_rows: set[str] = set()

    for page_number in range(max_pages):
        if current_url in seen_pages:
            break
        seen_pages.add(current_url)
        if page_number:
            time.sleep(delay)
        row, soup = extract_page(session, current_url, fields, timeout)
        fingerprint = json.dumps(row, sort_keys=True, ensure_ascii=False)
        if fingerprint not in seen_rows:
            results.append(row)
            seen_rows.add(fingerprint)

        if not next_selector:
            break
        next_link = soup.select_one(next_selector)
        href = next_link.get("href") if next_link else None
        if not href:
            break
        current_url = validate_url(urljoin(current_url, href))

    return results


def parse_fields(values: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"Invalid field {value!r}; use NAME=CSS_SELECTOR.")
        name, selector = value.split("=", 1)
        if not name.strip() or not selector.strip():
            raise ValueError(f"Invalid field {value!r}; name and selector are required.")
        fields[name.strip()] = selector.strip()
    if not fields:
        raise ValueError("Provide at least one --field NAME=CSS_SELECTOR.")
    return fields


def save_results(rows: list[dict[str, str]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0]) if rows else ["source_url"]
    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract selected fields from public HTML pages.")
    parser.add_argument("url", help="Starting public webpage URL")
    parser.add_argument("--field", action="append", default=[], metavar="NAME=CSS_SELECTOR",
                        help="Field to extract; repeat for multiple fields")
    parser.add_argument("--next-page", help="CSS selector for the next-page link")
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--delay", type=float, default=1.5, help="Delay between pages (minimum 1 second)")
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--output", type=Path, default=Path("output/scraped_data.csv"))
    args = parser.parse_args()

    try:
        fields = parse_fields(args.field)
        rows = scrape(args.url, fields, args.next_page, args.max_pages,
                      args.delay, args.timeout)
        save_results(rows, args.output)
        print(json.dumps({"pages_or_records_saved": len(rows), "output_file": str(args.output)}, indent=2))
    except (ValueError, requests.RequestException) as exc:
        parser.exit(1, f"Scraping failed: {exc}\n")


if __name__ == "__main__":
    main()
