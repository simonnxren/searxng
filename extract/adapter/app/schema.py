"""Firecrawl /v2/scrape request and response models (the wire contract Hermes' SDK uses).

Field names intentionally match Firecrawl's camelCase so the contract is byte-compatible.
"""

from pydantic import BaseModel, ConfigDict, Field


class ScrapeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    url: str
    formats: list[str] = Field(default_factory=lambda: ["markdown"])
    onlyMainContent: bool = True  # noqa: N815 — Firecrawl wire name
    includeTags: list[str] | None = None  # noqa: N815
    excludeTags: list[str] | None = None  # noqa: N815
    waitFor: int | None = None  # noqa: N815 — ms; full mapping in T3
    timeout: int | None = None
    proxy: str | None = None


class ScrapeMetadata(BaseModel):
    title: str | None = None
    description: str | None = None
    language: str | None = None
    sourceURL: str  # noqa: N815 — Firecrawl wire name
    statusCode: int  # noqa: N815


class ScrapeData(BaseModel):
    markdown: str | None = None
    html: str | None = None
    metadata: ScrapeMetadata


class ScrapeResponse(BaseModel):
    success: bool
    data: ScrapeData | None = None
    error: str | None = None
