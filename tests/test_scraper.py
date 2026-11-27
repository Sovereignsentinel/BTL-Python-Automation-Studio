from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).parents[1] / "02-website-scraper" / "scraper.py"
SPEC = spec_from_file_location("website_scraper", MODULE_PATH)
scraper = module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(scraper)


class FakeResponse:
    def __init__(self, text, url="https://example.com/"):
        self.text = text
        self.url = url
        self.headers = {"Content-Type": "text/html; charset=utf-8"}

    def raise_for_status(self):
        return None


class FakeSession:
    def __init__(self, pages):
        self.pages = pages
        self.headers = {}

    def get(self, url, timeout):
        if url not in self.pages:
            raise AssertionError(f"Unexpected URL: {url}")
        return FakeResponse(self.pages[url], url)


def test_extracts_selected_fields(monkeypatch):
    session = FakeSession({
        "https://example.com/": '<h1>Example title</h1><span class="price">$10</span>'
    })
    rows, _, _ = scraper.extract_page(
        session, "https://example.com/", {"title": "h1", "price": ".price"}, 10
    )
    assert rows[0]["title"] == "Example title"
    assert rows[0]["price"] == "$10"


def test_extracts_multiple_repeating_items_on_one_page(monkeypatch):
    html = """
    <article class="product"><h3>Book A</h3><span class="price">$10</span></article>
    <article class="product"><h3>Book B</h3><span class="price">$12</span></article>
    """
    session = FakeSession({"https://example.com/": html})
    rows, _, _ = scraper.extract_page(
        session, "https://example.com/", {"title": "h3", "price": ".price"},
        10, item_selector="article.product"
    )
    assert [row["title"] for row in rows] == ["Book A", "Book B"]
    assert [row["price"] for row in rows] == ["$10", "$12"]


def test_follows_pagination_and_deduplicates_records(monkeypatch):
    pages = {
        "https://example.com/": (
            '<article class="product"><h3>Book A</h3></article>'
            '<a class="next" href="/two">Next</a>'
        ),
        "https://example.com/two": (
            '<article class="product"><h3>Book A</h3></article>'
            '<article class="product"><h3>Book B</h3></article>'
        ),
    }
    session = FakeSession(pages)
    monkeypatch.setattr(scraper.requests, "Session", lambda: session)
    monkeypatch.setattr(scraper.time, "sleep", lambda _: None)
    rows, stats = scraper.scrape(
        "https://example.com/", {"title": "h3"}, "a.next", 3, 1,
        item_selector="article.product"
    )
    assert [row["title"] for row in rows] == ["Book A", "Book B"]
    assert stats == {"pages_visited": 2, "records_found": 2, "duplicates_removed": 1}


def test_rejects_non_http_urls():
    with pytest.raises(ValueError):
        scraper.validate_url("file:///etc/passwd")


def test_requires_minimum_delay():
    with pytest.raises(ValueError):
        scraper.scrape("https://example.com/", {"title": "h1"}, delay=0.2)


def test_rejects_invalid_output_extension(tmp_path):
    with pytest.raises(ValueError, match="csv or .xlsx"):
        scraper.save_results([], tmp_path / "data.json")


def test_exports_xlsx(tmp_path):
    output = tmp_path / "results.xlsx"
    scraper.save_results([{"source_url": "https://example.com", "title": "Book"}], output)
    assert output.exists()
    assert output.stat().st_size > 0
