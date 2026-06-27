"""FastAPI app exposing the Firecrawl /v2/scrape contract over Crawl4AI."""

from collections.abc import Awaitable, Callable
from functools import lru_cache

from fastapi import Depends, FastAPI

from . import crawler
from .cache import Cache, cache_key, make_cache
from .config import Settings, get_settings
from .documents import scrape_or_convert
from .mapper import CrawlOptions, CrawlResult, to_response
from .schema import ScrapeRequest, ScrapeResponse

app = FastAPI(title="web-extract-adapter", version="0.1.0")

Scraper = Callable[[CrawlOptions, Settings], Awaitable[CrawlResult]]


def get_scraper() -> Scraper:
    """Scraper dependency — overridden in tests so the contract needs no browser."""
    return crawler.scrape


@lru_cache
def get_cache() -> Cache:
    """Cache dependency — a singleton built from settings (disabled unless CACHE_ENABLED)."""
    return make_cache(get_settings())


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v2/scrape", response_model=ScrapeResponse, response_model_exclude_none=True)
async def scrape_endpoint(
    req: ScrapeRequest,
    settings: Settings = Depends(get_settings),
    scrape: Scraper = Depends(get_scraper),
    cache: Cache = Depends(get_cache),
) -> ScrapeResponse:
    key = cache_key(req)
    cached = await cache.get(key)
    if cached is not None:
        return cached
    try:
        result = await scrape_or_convert(req, settings, scrape)
    except Exception as exc:  # never leak a stack trace; return the Firecrawl error shape
        return ScrapeResponse(success=False, error=str(exc))
    response = to_response(req, result)
    if response.success:
        await cache.set(key, response)
    return response
