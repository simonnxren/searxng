"""Pure translation between the Firecrawl wire shape and Crawl4AI.

Kept free of any crawl4ai import so it is trivially unit-testable (no browser, no network).
`crawler.py` consumes `CrawlOptions` and produces `CrawlResult`; both are plain dataclasses.
"""

from dataclasses import dataclass, field

from .schema import ScrapeData, ScrapeMetadata, ScrapeRequest, ScrapeResponse


@dataclass
class CrawlOptions:
    """Normalized scrape options, decoupled from Crawl4AI's config objects."""

    url: str
    only_main_content: bool = True
    excluded_tags: list[str] = field(default_factory=list)
    css_selector: str | None = None
    wait_for_ms: int | None = None
    page_timeout_ms: int | None = None
    proxy: str | None = None


@dataclass
class CrawlResult:
    """Engine-agnostic scrape result that `to_response` turns into the Firecrawl shape."""

    success: bool
    status_code: int
    url: str
    markdown: str | None = None
    html: str | None = None
    title: str | None = None
    error: str | None = None


def to_crawl_options(req: ScrapeRequest) -> CrawlOptions:
    """Firecrawl request -> normalized crawl options. Full option fidelity lands in T3."""
    return CrawlOptions(
        url=req.url,
        only_main_content=req.onlyMainContent,
        excluded_tags=list(req.excludeTags or []),
        css_selector=", ".join(req.includeTags) if req.includeTags else None,
        wait_for_ms=req.waitFor,
        page_timeout_ms=req.timeout,
        proxy=req.proxy,
    )


def to_response(req: ScrapeRequest, result: CrawlResult) -> ScrapeResponse:
    """Crawl result -> Firecrawl response, including only the requested formats."""
    if not result.success:
        return ScrapeResponse(success=False, error=result.error or "scrape failed")

    formats = req.formats or ["markdown"]
    data = ScrapeData(
        markdown=result.markdown if "markdown" in formats else None,
        html=result.html if "html" in formats else None,
        metadata=ScrapeMetadata(
            title=result.title,
            sourceURL=result.url,
            statusCode=result.status_code,
        ),
    )
    return ScrapeResponse(success=True, data=data)
