"""Contract tests: POST /v2/scrape matches the Firecrawl wire shape Hermes' SDK expects.

The scraper dependency is overridden with a fake, so these run without crawl4ai/a browser.
"""

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app, get_scraper
from app.mapper import CrawlOptions, CrawlResult


def _fake_scraper(result: CrawlResult) -> Callable:
    async def _scrape(options: CrawlOptions, settings: Settings) -> CrawlResult:
        return result

    return _scrape


def test_health() -> None:
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_scrape_contract_shape() -> None:
    canned = CrawlResult(
        success=True,
        status_code=200,
        url="https://example.com",
        markdown="# Example",
        title="Example Domain",
    )
    app.dependency_overrides[get_scraper] = lambda: _fake_scraper(canned)
    try:
        client = TestClient(app)
        r = client.post("/v2/scrape", json={"url": "https://example.com", "formats": ["markdown"]})
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is True
        assert body["data"]["markdown"] == "# Example"
        assert body["data"]["metadata"]["sourceURL"] == "https://example.com"
        assert body["data"]["metadata"]["statusCode"] == 200
    finally:
        app.dependency_overrides.clear()


def test_scraper_exception_becomes_firecrawl_error() -> None:
    def _raiser() -> Callable:
        async def _scrape(options: CrawlOptions, settings: Settings) -> CrawlResult:
            raise RuntimeError("boom")

        return _scrape

    app.dependency_overrides[get_scraper] = _raiser
    try:
        client = TestClient(app)
        r = client.post("/v2/scrape", json={"url": "https://example.com"})
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is False
        assert "boom" in body["error"]
    finally:
        app.dependency_overrides.clear()


def test_scrape_error_returns_firecrawl_shape() -> None:
    failed = CrawlResult(success=False, status_code=0, url="https://x.example", error="blocked")
    app.dependency_overrides[get_scraper] = lambda: _fake_scraper(failed)
    try:
        client = TestClient(app)
        r = client.post("/v2/scrape", json={"url": "https://x.example"})
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is False
        assert body["error"] == "blocked"
        assert "data" not in body  # null data omitted
    finally:
        app.dependency_overrides.clear()
