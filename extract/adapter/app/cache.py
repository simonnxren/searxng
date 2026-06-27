"""Optional response cache backed by the existing SearXNG Valkey.

Designed to fail open: if caching is disabled or the backend is unreachable, every operation
degrades to a no-op (a cache miss), never an error in the request path.
"""

import hashlib
import json
from dataclasses import dataclass

from .config import Settings
from .schema import ScrapeRequest, ScrapeResponse


def cache_key(req: ScrapeRequest) -> str:
    """Deterministic key over the request fields that affect the output."""
    payload = {
        "url": req.url,
        "formats": sorted(req.formats),
        "onlyMainContent": req.onlyMainContent,
        "includeTags": req.includeTags,
        "excludeTags": req.excludeTags,
        "waitFor": req.waitFor,
        "timeout": req.timeout,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return f"scrape:{digest}"


@dataclass
class Cache:
    """Thin wrapper over an async redis/valkey client. backend=None means disabled."""

    backend: object | None
    ttl: int = 3600

    async def get(self, key: str) -> ScrapeResponse | None:
        if self.backend is None:
            return None
        try:
            raw = await self.backend.get(key)  # type: ignore[union-attr]
        except Exception:
            return None
        if not raw:
            return None
        try:
            return ScrapeResponse.model_validate_json(raw)
        except Exception:
            return None

    async def set(self, key: str, response: ScrapeResponse) -> None:
        if self.backend is None:
            return
        try:
            await self.backend.set(key, response.model_dump_json(), ex=self.ttl)  # type: ignore[union-attr]
        except Exception:
            return


def make_cache(settings: Settings) -> Cache:
    if not settings.cache_enabled or not settings.valkey_url:
        return Cache(backend=None)
    try:
        from redis.asyncio import from_url  # lazy: redis only needed when caching is on

        return Cache(backend=from_url(settings.valkey_url), ttl=settings.cache_ttl)
    except Exception:
        return Cache(backend=None)
