"""Crawl4AI engine wrapper.

crawl4ai is imported lazily inside `scrape` so the rest of the app (and the unit/contract
tests) load without a browser. Stealth/proxy (T5), full waitFor mapping (T3), and document
routing (T6) extend this; T1 covers the basic markdown+html path.
"""

from .config import Settings
from .mapper import CrawlOptions, CrawlResult, browser_plan, run_config_kwargs


def _build_crawler(plan: dict):
    """Construct AsyncWebCrawler with the stealth/proxy plan.

    NOTE: the exact UndetectedAdapter wiring is version-sensitive; verify against the
    installed crawl4ai at deploy time. Falls back to plain stealth if the adapter import
    or strategy signature differs.
    """
    from crawl4ai import AsyncWebCrawler, BrowserConfig

    browser_config = BrowserConfig(
        headless=plan["headless"],
        enable_stealth=plan["enable_stealth"],
        proxy_config=plan["proxy_config"],
    )
    if plan["undetected"]:
        try:
            from crawl4ai import UndetectedAdapter
            from crawl4ai.async_crawler_strategy import AsyncPlaywrightCrawlerStrategy

            strategy = AsyncPlaywrightCrawlerStrategy(
                browser_config=browser_config, browser_adapter=UndetectedAdapter()
            )
            return AsyncWebCrawler(crawler_strategy=strategy, config=browser_config)
        except (ImportError, TypeError):
            pass  # fall back to plain stealth below
    return AsyncWebCrawler(config=browser_config)


async def scrape(options: CrawlOptions, settings: Settings) -> CrawlResult:
    # Lazy import: keeps crawl4ai/Playwright out of the import graph for tests.
    from crawl4ai import CacheMode, CrawlerRunConfig
    from crawl4ai.content_filter_strategy import PruningContentFilter
    from crawl4ai.markdown_generation_strategy import DefaultMarkdownGenerator

    md_generator = DefaultMarkdownGenerator(
        content_filter=PruningContentFilter() if options.only_main_content else None
    )
    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        markdown_generator=md_generator,
        **run_config_kwargs(options),
    )

    async with _build_crawler(browser_plan(settings, options)) as crawler:
        result = await crawler.arun(url=options.url, config=run_config)

    markdown = None
    if result.markdown is not None:
        # Prefer the pruned "fit" markdown; fall back to raw.
        markdown = getattr(result.markdown, "fit_markdown", None) or getattr(
            result.markdown, "raw_markdown", None
        )

    metadata = result.metadata or {}
    return CrawlResult(
        success=bool(result.success),
        status_code=result.status_code or (200 if result.success else 0),
        url=options.url,
        markdown=markdown,
        html=result.cleaned_html,
        title=metadata.get("title"),
        description=metadata.get("description"),
        language=metadata.get("language"),
        error=result.error_message,
    )
