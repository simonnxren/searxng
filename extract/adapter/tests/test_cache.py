"""Unit tests for the optional response cache (T7). No real Valkey/redis required."""

import asyncio

from app.cache import Cache, cache_key
from app.schema import ScrapeData, ScrapeMetadata, ScrapeRequest, ScrapeResponse


def _resp(md: str) -> ScrapeResponse:
    return ScrapeResponse(
        success=True,
        data=ScrapeData(
            markdown=md, metadata=ScrapeMetadata(sourceURL="https://x", statusCode=200)
        ),
    )


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    async def get(self, key: str):
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.store[key] = value


class BoomRedis:
    async def get(self, key: str):
        raise RuntimeError("backend down")

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        raise RuntimeError("backend down")


def test_cache_key_stable_and_sensitive() -> None:
    a = cache_key(ScrapeRequest(url="https://x", formats=["markdown"]))
    b = cache_key(ScrapeRequest(url="https://x", formats=["markdown"]))
    c = cache_key(ScrapeRequest(url="https://y", formats=["markdown"]))
    assert a == b
    assert a != c


def test_disabled_cache_is_noop() -> None:
    cache = Cache(backend=None)
    assert asyncio.run(cache.get("k")) is None
    asyncio.run(cache.set("k", _resp("# Hi")))  # must not raise


def test_cache_roundtrip() -> None:
    cache = Cache(backend=FakeRedis())

    async def run() -> ScrapeResponse | None:
        await cache.set("k", _resp("# Hi"))
        return await cache.get("k")

    got = asyncio.run(run())
    assert got is not None
    assert got.data is not None
    assert got.data.markdown == "# Hi"


def test_cache_tolerates_backend_errors() -> None:
    cache = Cache(backend=BoomRedis())
    assert asyncio.run(cache.get("k")) is None  # error -> miss, not crash
    asyncio.run(cache.set("k", _resp("# Hi")))  # error swallowed
