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
        self.content = text.encode()
        self.url = url
        self.encoding = "utf-8"
        self.status_code = 200
        self.headers = {"Content-Type": "text/html; charset=utf-8"}

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size=65536):
        yield self.content

    def close(self):
        return None


@pytest.fixture
def allow_test_host(monkeypatch):
    monkeypatch.setattr(scraper, "is_public_host", lambda _host: True)


class FakeSession:
    def __init__(self, pages):
        self.pages = pages
        self.headers = {}

    def get(self, url, timeout, allow_redirects=False, stream=True):
        if url not in self.pages:
            raise AssertionError(f"Unexpected URL: {url}")
        return FakeResponse(self.pages[url], url)

    def close(self):
        return None


def test_extracts_selected_fields(allow_test_host):
    session = FakeSession({"https://example.com/": '<h1>Example title</h1><span class="price">$10</span>'})
    rows, _, _ = scraper.extract_page(
        session, "https://example.com/", {"title": "h1", "price": ".price"}, 10
    )
    assert rows[0]["title"] == "Example title"
    assert rows[0]["price"] == "$10"


def test_extracts_multiple_repeating_items_on_one_page(allow_test_host):
    html = '<article class="product"><h3>Book A</h3></article><article class="product"><h3>Book B</h3></article>'
    session = FakeSession({"https://example.com/": html})
    rows, _, _ = scraper.extract_page(
        session, "https://example.com/", {"title": "h3"}, 10, item_selector="article.product"
    )
    assert [row["title"] for row in rows] == ["Book A", "Book B"]


def test_preserves_records_with_identical_selected_values(monkeypatch, allow_test_host):
    html = '<article class="product"><h3>Same</h3></article><article class="product"><h3>Same</h3></article>'
    session = FakeSession({"https://example.com/": html})
    monkeypatch.setattr(scraper.requests, "Session", lambda: session)
    rows, stats = scraper.scrape(
        "https://example.com/", {"title": "h3"}, max_pages=1, item_selector="article.product"
    )
    assert len(rows) == 2
    assert stats["records_found"] == 2


def test_rejects_non_http_urls():
    with pytest.raises(ValueError):
        scraper.validate_url("file:///etc/passwd")


def test_rejects_embedded_credentials():
    with pytest.raises(ValueError, match="credentials"):
        scraper.validate_url("https://user:pass@example.com/")


def test_rejects_non_public_dns(monkeypatch):
    # Simulate a DNS response containing a loopback address.
    answers = [
        (scraper.socket.AF_INET, scraper.socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))
    ]
    monkeypatch.setattr(scraper.socket, "getaddrinfo", lambda *args, **kwargs: answers)
    with pytest.raises(ValueError, match="non-public"):
        scraper.is_public_host("localhost")


def test_requires_minimum_delay():
    with pytest.raises(ValueError):
        scraper.scrape("https://example.com/", {"title": "h1"}, delay=0.2)


def test_rejects_cross_domain_pagination(monkeypatch, allow_test_host):
    pages = {"https://example.com/": '<a class="next" href="https://other.example/two">Next</a>'}
    monkeypatch.setattr(scraper.requests, "Session", lambda: FakeSession(pages))
    with pytest.raises(ValueError, match="Cross-domain pagination"):
        scraper.scrape("https://example.com/", {"title": "h1"}, "a.next", max_pages=2)


def test_rejects_empty_item_selector(allow_test_host):
    session = FakeSession({"https://example.com/": "<html><body>nothing here</body></html>"})
    with pytest.raises(ValueError, match="No records matched"):
        scraper.extract_page(session, "https://example.com/", {"title": "h1"}, 10, "article.card")


def test_exports_xlsx(tmp_path):
    output = tmp_path / "results.xlsx"
    scraper.save_results([{"source_url": "https://example.com", "title": "Book"}], output)
    assert output.exists()
    assert output.stat().st_size > 0


def test_refuses_empty_export(tmp_path):
    with pytest.raises(ValueError, match="empty export"):
        scraper.save_results([], tmp_path / "empty.csv")


def test_formula_like_export_values_are_escaped(tmp_path):
    output = tmp_path / "safe.csv"
    scraper.save_results([{"title": "=1+1"}], output)
    assert "'=1+1" in output.read_text(encoding="utf-8-sig")


def test_failed_export_does_not_publish_partial_file(tmp_path, monkeypatch):
    output = tmp_path / "interrupted.csv"

    class BrokenWriter:
        def __init__(self, *args, **kwargs):
            pass

        def writeheader(self):
            pass

        def writerows(self, rows):
            raise OSError("simulated disk failure")

    monkeypatch.setattr(scraper.csv, "DictWriter", BrokenWriter)
    with pytest.raises(OSError, match="simulated disk failure"):
        scraper.save_results([{"title": "Book"}], output)

    assert not output.exists()
    assert list(tmp_path.iterdir()) == []


def test_export_refuses_overwrite(tmp_path):
    output = tmp_path / "data.csv"
    output.write_text("old", encoding="utf-8")
    with pytest.raises(FileExistsError):
        scraper.save_results([{"title": "new"}], output)
