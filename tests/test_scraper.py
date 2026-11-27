from pathlib import Path

import pytest

from importlib.util import module_from_spec, spec_from_file_location

MODULE_PATH = Path(__file__).parents[1] / "02-website-scraper" / "scraper.py"
SPEC = spec_from_file_location("website_scraper", MODULE_PATH)
scraper = module_from_spec(SPEC)
assert SPEC.loader is not None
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
        return FakeResponse(self.pages[url], url)


def test_extracts_selected_fields(monkeypatch):
    session = FakeSession({
        "https://example.com/": '<html><h1>Example title</h1><span class="price">$10</span></html>'
    })
    row, _ = scraper.extract_page(
        session, "https://example.com/", {"title": "h1", "price": ".price"}, 10
    )
    assert row["title"] == "Example title"
    assert row["price"] == "$10"


def test_follows_pagination_and_deduplicates(monkeypatch):
    pages = {
        "https://example.com/": '<h1>Page one</h1><a class="next" href="/two">Next</a>',
        "https://example.com/two": '<h1>Page two</h1>',
    }
    session = FakeSession(pages)
    monkeypatch.setattr(scraper.requests, "Session", lambda: session)
    monkeypatch.setattr(scraper.time, "sleep", lambda _: None)
    rows = scraper.scrape("https://example.com/", {"title": "h1"}, "a.next", 3, 1)
    assert [row["title"] for row in rows] == ["Page one", "Page two"]


def test_rejects_non_http_urls():
    with pytest.raises(ValueError):
        scraper.validate_url("file:///etc/passwd")


def test_requires_minimum_delay():
    with pytest.raises(ValueError):
        scraper.scrape("https://example.com/", {"title": "h1"}, delay=0.2)
