"""Pure translation between the Firecrawl wire shape and Crawl4AI.

Kept free of any crawl4ai import so it is trivially unit-testable (no browser, no network).
`crawler.py` consumes `CrawlOptions` and produces `CrawlResult`; both are plain dataclasses.
"""

from dataclasses import dataclass, field

from .config import Settings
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
    description: str | None = None
    language: str | None = None
    error: str | None = None


def run_config_kwargs(options: CrawlOptions) -> dict:
    """Pure: option-derived kwargs for Crawl4AI's CrawlerRunConfig.

    Only includes keys that are actually set, so unset options keep Crawl4AI's own defaults.
    `only_main_content` is intentionally absent — it drives the markdown generator's content
    filter in crawler.py, not the run config.
    """
    kwargs: dict = {}
    if options.excluded_tags:
        kwargs["excluded_tags"] = options.excluded_tags
    if options.css_selector:
        kwargs["css_selector"] = options.css_selector
    if options.page_timeout_ms:
        kwargs["page_timeout"] = options.page_timeout_ms  # Crawl4AI page_timeout is ms
    if options.wait_for_ms:
        kwargs["delay_before_return_html"] = options.wait_for_ms / 1000  # Crawl4AI wants seconds
    return kwargs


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


def browser_plan(settings: Settings, options: CrawlOptions) -> dict:
    """Pure: derive the stealth/proxy intent for Crawl4AI's BrowserConfig.

    - stealth_mode `off` → no stealth; `stealth` → fingerprint patching; `undetected` →
      strongest tier (CDP-leak patches), which crawler.py realizes via UndetectedAdapter.
    - A per-request `proxy` overrides the configured `PROXY_*`. Proxies are paid/non-OSS and
      stay opt-in (Checkpoint B) — this only forwards whatever is configured.
    """
    mode = settings.stealth_mode
    plan: dict = {
        "headless": True,
        "enable_stealth": mode in ("stealth", "undetected"),
        "undetected": mode == "undetected",
        "proxy_config": None,
    }
    if options.proxy:
        plan["proxy_config"] = {"server": options.proxy}
    elif settings.proxy_server:
        proxy_config = {"server": settings.proxy_server}
        if settings.proxy_username:
            proxy_config["username"] = settings.proxy_username
        if settings.proxy_password:
            proxy_config["password"] = settings.proxy_password
        plan["proxy_config"] = proxy_config
    return plan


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
            description=result.description,
            language=result.language,
            sourceURL=result.url,
            statusCode=result.status_code,
        ),
    )
    return ScrapeResponse(success=True, data=data)
