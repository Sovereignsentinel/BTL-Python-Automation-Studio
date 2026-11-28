"""Extract records from authorised public HTML pages with conservative network controls."""
from __future__ import annotations

import argparse
import csv
import ipaddress
import json
import os
import socket
import tempfile
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from openpyxl import Workbook

DEFAULT_USER_AGENT = "BTLPortfolioScraper/2.0 (contact: operator; respectful public-data research)"
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5


def validate_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("URL must be a complete http:// or https:// address.")
    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed.")
    if parsed.port not in (None, 80, 443):
        raise ValueError("Only standard HTTP/HTTPS ports are allowed.")
    return url


def is_public_ip(address: str) -> bool:
    """Return whether an IP address is globally routable."""
    try:
        return ipaddress.ip_address(address.split("%")[0]).is_global
    except ValueError:
        return False


def is_public_host(hostname: str) -> bool:
    """Reject localhost and any DNS answer that is not globally routable."""
    try:
        answers = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve website host: {hostname}") from exc
    if not answers:
        raise ValueError(f"Website host did not resolve: {hostname}")
    for answer in answers:
        if not is_public_ip(answer[4][0]):
            raise ValueError(f"Website host resolves to a non-public address: {hostname}")
    return True


def select_text(container: BeautifulSoup, selector: str) -> str:
    element = container.select_one(selector)
    return element.get_text(" ", strip=True) if element else ""


def _get_public_response(session: requests.Session, url: str, timeout: int, allowed_host: str):
    current = validate_url(url)
    for redirect_count in range(MAX_REDIRECTS + 1):
        parsed = urlparse(current)
        if parsed.hostname != allowed_host:
            raise ValueError("Cross-domain redirects and pagination are blocked by default.")
        is_public_host(parsed.hostname)
        response = session.get(current, timeout=timeout, allow_redirects=False, stream=True)
        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("Location")
            response.close()
            if not location or redirect_count == MAX_REDIRECTS:
                raise ValueError("Redirect limit reached or redirect location missing.")
            current = validate_url(urljoin(current, location))
            continue
        response.raise_for_status()
        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_RESPONSE_BYTES:
            response.close()
            raise ValueError(f"Page exceeds the {MAX_RESPONSE_BYTES // (1024 * 1024)} MB response limit.")
        content_type = response.headers.get("Content-Type", "").lower()
        if "html" not in content_type:
            response.close()
            raise ValueError(f"Expected HTML, received {content_type or 'unknown content type'}.")
        chunks = []
        total_bytes = 0
        for chunk in response.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            total_bytes += len(chunk)
            if total_bytes > MAX_RESPONSE_BYTES:
                response.close()
                raise ValueError(f"Page exceeds the {MAX_RESPONSE_BYTES // (1024 * 1024)} MB response limit.")
            chunks.append(chunk)
        content = b"".join(chunks)
        response._btl_text = content.decode(response.encoding or "utf-8", errors="replace")
        return response
    raise ValueError("Too many redirects.")


def extract_page(session: requests.Session, url: str, fields: dict[str, str],
                 timeout: int, item_selector: str | None = None,
                 allowed_host: str | None = None):
    host = allowed_host or urlparse(validate_url(url)).hostname
    response = _get_public_response(session, url, timeout, host)
    canonical_url = response.url
    try:
        soup = BeautifulSoup(response._btl_text, "html.parser")
        containers = soup.select(item_selector) if item_selector else [soup]
        if item_selector and not containers:
            raise ValueError(f"No records matched item selector: {item_selector}")
        rows = []
        for container in containers:
            row = {"source_url": canonical_url}
            for name, selector in fields.items():
                row[name] = select_text(container, selector)
            rows.append(row)
        return rows, soup, canonical_url
    finally:
        response.close()


def scrape(start_url: str, fields: dict[str, str], next_selector: str | None = None,
           max_pages: int = 1, delay: float = 1.5, timeout: int = 20,
           user_agent: str = DEFAULT_USER_AGENT, item_selector: str | None = None):
    if max_pages < 1 or max_pages > 100:
        raise ValueError("max_pages must be between 1 and 100.")
    if delay < 1:
        raise ValueError("delay must be at least 1 second.")
    if timeout < 1 or timeout > 120:
        raise ValueError("timeout must be between 1 and 120 seconds.")
    if not fields:
        raise ValueError("Provide at least one field selector.")
    start_url = validate_url(start_url)
    allowed_host = urlparse(start_url).hostname
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    results, seen_pages, seen_rows = [], set(), set()
    duplicates_removed = pages_visited = 0
    try:
        current_url = start_url
        for page_number in range(max_pages):
            if current_url in seen_pages:
                break
            seen_pages.add(current_url)
            if page_number:
                time.sleep(delay)
            page_rows, soup, canonical_url = extract_page(
                session, current_url, fields, timeout, item_selector, allowed_host
            )
            pages_visited += 1
            for row in page_rows:
                # Do not silently collapse legitimate records that share selected values.
                results.append(row)
            if not next_selector:
                break
            link = soup.select_one(next_selector)
            href = link.get("href") if link else None
            if not href:
                break
            current_url = validate_url(urljoin(canonical_url, href))
            if urlparse(current_url).hostname != allowed_host:
                raise ValueError("Cross-domain pagination is blocked. Use a same-domain next-page link.")
        if not results:
            raise ValueError("No records were extracted. Check the URL and CSS selectors.")
        return results, {
            "pages_visited": pages_visited,
            "records_found": len(results),
            "duplicates_removed": duplicates_removed,
        }
    finally:
        session.close()


def parse_fields(values: list[str]) -> dict[str, str]:
    fields = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"Invalid field {value!r}; use NAME=CSS_SELECTOR.")
        name, selector = value.split("=", 1)
        if not name.strip() or not selector.strip():
            raise ValueError(f"Invalid field {value!r}; name and selector are required.")
        if name.strip() == "source_url":
            raise ValueError("'source_url' is reserved.")
        fields[name.strip()] = selector.strip()
    if not fields:
        raise ValueError("Provide at least one --field NAME=CSS_SELECTOR.")
    return fields


def _safe_cell(value):
    if isinstance(value, str) and value.lstrip(" \\t\\r\\n").startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def save_results(rows: list[dict[str, str]], output: Path, overwrite: bool = False) -> None:
    if output.suffix.lower() not in {".csv", ".xlsx"}:
        raise ValueError("Output file must end in .csv or .xlsx.")
    if not rows:
        raise ValueError("Refusing to create an empty export; no records were extracted.")
    if output.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing file: {output}. Use --overwrite.")
    output.parent.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0])
    safe_rows = [{key: _safe_cell(value) for key, value in row.items()} for row in rows]

    # Stage the complete export beside its destination, then publish it atomically.
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{output.stem}.", suffix=output.suffix, dir=output.parent
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        if output.suffix.lower() == ".csv":
            with temporary_path.open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.DictWriter(handle, fieldnames=columns)
                writer.writeheader()
                writer.writerows(safe_rows)
                handle.flush()
                os.fsync(handle.fileno())
        else:
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Scraped Data"
            sheet.append(columns)
            for row in safe_rows:
                sheet.append([row.get(column, "") for column in columns])
            workbook.save(temporary_path)

        if overwrite:
            os.replace(temporary_path, output)
        else:
            # Hard-link creation is atomic and fails if another process created output.
            os.link(temporary_path, output)
            temporary_path.unlink()
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract authorised public HTML records to CSV/XLSX.",
        epilog="Same-host navigation only; public IP destinations only; no login, paywall, CAPTCHA or access-control bypass.",
    )
    parser.add_argument("url", help="Starting public webpage URL")
    parser.add_argument("--field", action="append", default=[], metavar="NAME=CSS_SELECTOR")
    parser.add_argument("--item-selector", help="CSS selector matching each repeated card/record")
    parser.add_argument("--next-page", help="CSS selector for a same-domain next-page link")
    parser.add_argument("--max-pages", type=int, default=1, help="Maximum pages (1-100)")
    parser.add_argument("--delay", type=float, default=1.5, help="Delay between pages (minimum 1 second)")
    parser.add_argument("--timeout", type=int, default=20, help="Per-request timeout (1-120 seconds)")
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT)
    parser.add_argument("--output", type=Path, default=Path("output/scraped_data.csv"))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        fields = parse_fields(args.field)
        rows, stats = scrape(args.url, fields, args.next_page, args.max_pages,
                             args.delay, args.timeout, args.user_agent, args.item_selector)
        save_results(rows, args.output, args.overwrite)
        print(json.dumps({**stats, "output_file": str(args.output)}, indent=2))
    except (ValueError, requests.RequestException, OSError, socket.error) as exc:
        parser.exit(1, f"Scraping failed: {exc}\\n")


if __name__ == "__main__":
    main()
