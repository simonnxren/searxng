"""Unit tests for document detection + Docling routing (T6). Docling is mocked via respx."""

import asyncio

import respx
from httpx import Response

from app.config import Settings
from app.documents import convert_via_docling, document_kind, scrape_or_convert
from app.mapper import CrawlOptions, CrawlResult
from app.schema import ScrapeRequest

DOCLING = "http://docling.test:5001"


def _settings() -> Settings:
    return Settings(docling_url=DOCLING)


def test_document_kind_pdf() -> None:
    assert document_kind("https://x.test/file.pdf") == "pdf"
    assert document_kind("https://x.test/a", content_type="application/pdf") == "pdf"


def test_document_kind_office() -> None:
    assert document_kind("https://x.test/report.docx") == "office"
    assert document_kind("https://x.test/sheet.xlsx?dl=1") == "office"


def test_document_kind_html_default() -> None:
    assert document_kind("https://x.test/article") == "html"


def test_convert_via_docling_parses_markdown() -> None:
    with respx.mock:
        respx.post(f"{DOCLING}/v1/convert/source").mock(
            return_value=Response(200, json={"document": {"md_content": "# Doc"}})
        )
        result = asyncio.run(convert_via_docling("https://x.test/f.docx", DOCLING))
    assert result.success is True
    assert result.markdown == "# Doc"
    assert result.url == "https://x.test/f.docx"


def _fake_scraper(result: CrawlResult):
    async def _scrape(options: CrawlOptions, settings: Settings) -> CrawlResult:
        return result

    return _scrape


def test_office_url_routes_to_docling_not_scraper() -> None:
    # Scraper would return junk for office docs; routing must skip it.
    scraper = _fake_scraper(CrawlResult(success=False, status_code=0, url="x", error="no"))
    with respx.mock:
        respx.post(f"{DOCLING}/v1/convert/source").mock(
            return_value=Response(200, json={"document": {"md_content": "# Sheet"}})
        )
        res = asyncio.run(
            scrape_or_convert(ScrapeRequest(url="https://x.test/s.xlsx"), _settings(), scraper)
        )
    assert res.success is True
    assert res.markdown == "# Sheet"


def test_pdf_empty_markdown_falls_back_to_docling() -> None:
    empty = CrawlResult(success=True, status_code=200, url="https://x.test/f.pdf", markdown="")
    scraper = _fake_scraper(empty)
    with respx.mock:
        respx.post(f"{DOCLING}/v1/convert/source").mock(
            return_value=Response(200, json={"document": {"md_content": "# Scanned"}})
        )
        res = asyncio.run(
            scrape_or_convert(ScrapeRequest(url="https://x.test/f.pdf"), _settings(), scraper)
        )
    assert res.markdown == "# Scanned"


def test_html_uses_scraper_result() -> None:
    good = CrawlResult(success=True, status_code=200, url="https://x.test/a", markdown="# Page")
    res = asyncio.run(
        scrape_or_convert(ScrapeRequest(url="https://x.test/a"), _settings(), _fake_scraper(good))
    )
    assert res.markdown == "# Page"
