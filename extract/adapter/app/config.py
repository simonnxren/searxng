"""Env-driven settings for the web-extract adapter (see ../.env.example, side A)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Stealth tier for Crawl4AI: undetected | stealth | off.
    stealth_mode: str = "undetected"
    # Optional residential proxy (paid; a per-request `proxy` can override).
    proxy_server: str | None = None
    proxy_username: str | None = None
    proxy_password: str | None = None
    # Document sidecar (office docs + scanned PDFs).
    docling_url: str = "http://127.0.0.1:5001"
    # Optional response cache (reuses the SearXNG Valkey).
    cache_enabled: bool = False
    valkey_url: str | None = None
    cache_ttl: int = 3600


@lru_cache
def get_settings() -> Settings:
    return Settings()
