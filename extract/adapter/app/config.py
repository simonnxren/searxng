"""Env-driven settings for the web-extract adapter (see ../.env.example, side A)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    adapter_port: int = 3002
    # Output formats used when the caller omits `formats`.
    default_formats: list[str] = ["markdown"]
    # Stealth tier for Crawl4AI: undetected | stealth | off. Wired in T5.
    stealth_mode: str = "undetected"
    # Optional residential proxy (paid; wired in T5). Kept here so config is the single source.
    proxy_server: str | None = None
    proxy_username: str | None = None
    proxy_password: str | None = None
    # Document sidecar (wired in T6).
    docling_url: str = "http://127.0.0.1:5001"
    # Optional response cache (wired in T7).
    cache_enabled: bool = False
    valkey_url: str | None = None
    cache_ttl: int = 3600


@lru_cache
def get_settings() -> Settings:
    return Settings()
