"""Unit tests for the pure Firecrawl <-> Crawl4AI translation (mapper.py)."""

from app.mapper import CrawlResult, to_crawl_options, to_response
from app.schema import ScrapeRequest


def test_to_crawl_options_passthrough() -> None:
    opts = to_crawl_options(ScrapeRequest(url="https://example.com"))
    assert opts.url == "https://example.com"
    assert opts.only_main_content is True  # Firecrawl default


def test_to_response_happy_markdown() -> None:
    req = ScrapeRequest(url="https://example.com", formats=["markdown"])
    result = CrawlResult(
        success=True,
        status_code=200,
        url="https://example.com",
        markdown="# Hi",
        html="<h1>Hi</h1>",
        title="Hi",
    )
    res = to_response(req, result)
    assert res.success is True
    assert res.data is not None
    assert res.data.markdown == "# Hi"
    assert res.data.html is None  # html not requested -> omitted
    assert res.data.metadata.sourceURL == "https://example.com"
    assert res.data.metadata.statusCode == 200
    assert res.data.metadata.title == "Hi"


def test_to_response_includes_html_when_requested() -> None:
    req = ScrapeRequest(url="https://example.com", formats=["markdown", "html"])
    result = CrawlResult(
        success=True,
        status_code=200,
        url="https://example.com",
        markdown="# Hi",
        html="<h1>Hi</h1>",
    )
    res = to_response(req, result)
    assert res.data is not None
    assert res.data.html == "<h1>Hi</h1>"


def test_to_response_maps_description_and_language() -> None:
    req = ScrapeRequest(url="https://example.com")
    result = CrawlResult(
        success=True,
        status_code=200,
        url="https://example.com",
        markdown="# Hi",
        title="Hi",
        description="A page",
        language="en",
    )
    res = to_response(req, result)
    assert res.data is not None
    assert res.data.metadata.description == "A page"
    assert res.data.metadata.language == "en"


def test_to_response_error_path() -> None:
    req = ScrapeRequest(url="https://x.example")
    result = CrawlResult(success=False, status_code=0, url="https://x.example", error="boom")
    res = to_response(req, result)
    assert res.success is False
    assert res.error == "boom"
    assert res.data is None
