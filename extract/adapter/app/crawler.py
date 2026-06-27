"""Crawl4AI engine wrapper.

crawl4ai is imported lazily inside `scrape` so the rest of the app (and the unit/contract
tests) load without a browser. Stealth/proxy (T5), full waitFor mapping (T3), and document
routing (T6) extend this; T1 covers the basic markdown+html path.
"""

from .config import Settings
from .mapper import CrawlOptions, CrawlResult, run_config_kwargs


async def scrape(options: CrawlOptions, settings: Settings) -> CrawlResult:
    # Lazy import: keeps crawl4ai/Playwright out of the import graph for tests.
    from crawl4ai import AsyncWebCrawler, CacheMode, CrawlerRunConfig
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

    async with AsyncWebCrawler() as crawler:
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
