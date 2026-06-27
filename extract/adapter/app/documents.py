"""Document detection and Docling routing.

Crawl4AI parses born-digital PDFs; office formats and scanned (image-only) PDFs go to the
Docling sidecar. Routing: office → Docling directly; PDF → Crawl4AI, falling back to Docling
when no text layer is found; everything else → Crawl4AI.
"""

from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

import httpx

from .config import Settings
from .mapper import CrawlOptions, CrawlResult, to_crawl_options
from .schema import ScrapeRequest

_OFFICE_EXT = (".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt", ".odt", ".rtf")
_OFFICE_MIME = (
    "officedocument",
    "msword",
    "ms-excel",
    "ms-powerpoint",
    "opendocument",
    "rtf",
)

Scraper = Callable[[CrawlOptions, Settings], Awaitable[CrawlResult]]


def document_kind(url: str, content_type: str | None = None) -> str:
    """Classify a target as 'pdf' | 'office' | 'html' (extension first, then content-type)."""
    path = urlsplit(url).path.lower()
    if path.endswith(".pdf"):
        return "pdf"
    if path.endswith(_OFFICE_EXT):
        return "office"
    if content_type:
        ct = content_type.lower()
        if "application/pdf" in ct:
            return "pdf"
        if any(token in ct for token in _OFFICE_MIME):
            return "office"
    return "html"


async def _head_content_type(url: str) -> str | None:
    """Best-effort Content-Type via a HEAD request (follows redirects). None on any error."""
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            resp = await client.head(url)
        return resp.headers.get("content-type")
    except Exception:
        return None


async def convert_via_docling(url: str, docling_url: str) -> CrawlResult:
    """Convert a document URL to Markdown via docling-serve.

    Request/response verified against docling-serve-cpu (ConvertSourcesRequest ->
    sources[kind=http]; response document.md_content); parsing stays tolerant of alternates.
    """
    payload = {"sources": [{"kind": "http", "url": url}], "options": {"to_formats": ["md"]}}
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(f"{docling_url}/v1/convert/source", json=payload)
    if resp.status_code != 200:
        return CrawlResult(
            success=False,
            status_code=resp.status_code,
            url=url,
            error=f"docling {resp.status_code}",
        )
    data = resp.json()
    doc = data.get("document") or {}
    markdown = doc.get("md_content") or data.get("md_content") or data.get("markdown")
    return CrawlResult(
        success=bool(markdown),
        status_code=200,
        url=url,
        markdown=markdown,
        error=None if markdown else "docling returned no markdown",
    )


async def scrape_or_convert(
    req: ScrapeRequest, settings: Settings, scraper: Scraper
) -> CrawlResult:
    """Route a request to Crawl4AI or Docling and return an engine-agnostic result."""
    kind = document_kind(req.url)
    if kind == "office":
        return await convert_via_docling(req.url, settings.docling_url)

    result = await scraper(to_crawl_options(req), settings)

    # Born-digital PDF works in Crawl4AI; scanned PDFs yield no text -> Docling fallback.
    if kind == "pdf" and not (result.success and result.markdown):
        return await convert_via_docling(req.url, settings.docling_url)

    # Extension didn't reveal a document, but the crawl came back empty/failed — the URL may
    # still be a PDF/office doc (e.g. arxiv.org/pdf/<id>). Probe Content-Type and re-route.
    if kind == "html" and not (result.success and result.markdown):
        ct_kind = document_kind(req.url, content_type=await _head_content_type(req.url))
        if ct_kind in ("pdf", "office"):
            return await convert_via_docling(req.url, settings.docling_url)

    return result
