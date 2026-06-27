"""Unit tests for the pure stealth/proxy plan derivation (T5)."""

from app.config import Settings
from app.mapper import CrawlOptions, browser_plan


def _opts(proxy: str | None = None) -> CrawlOptions:
    return CrawlOptions(url="https://example.com", proxy=proxy)


def test_off_mode_disables_stealth() -> None:
    plan = browser_plan(Settings(stealth_mode="off"), _opts())
    assert plan["enable_stealth"] is False
    assert plan["undetected"] is False


def test_stealth_mode() -> None:
    plan = browser_plan(Settings(stealth_mode="stealth"), _opts())
    assert plan["enable_stealth"] is True
    assert plan["undetected"] is False


def test_undetected_mode() -> None:
    plan = browser_plan(Settings(stealth_mode="undetected"), _opts())
    assert plan["enable_stealth"] is True
    assert plan["undetected"] is True


def test_no_proxy() -> None:
    assert browser_plan(Settings(stealth_mode="off"), _opts())["proxy_config"] is None


def test_settings_proxy_with_credentials() -> None:
    settings = Settings(
        stealth_mode="undetected",
        proxy_server="http://pool:8000",
        proxy_username="u",
        proxy_password="p",
    )
    pc = browser_plan(settings, _opts())["proxy_config"]
    assert pc == {"server": "http://pool:8000", "username": "u", "password": "p"}


def test_per_request_proxy_overrides_settings() -> None:
    settings = Settings(stealth_mode="off", proxy_server="http://pool:8000", proxy_username="u")
    pc = browser_plan(settings, _opts(proxy="http://override:9000"))["proxy_config"]
    assert pc == {"server": "http://override:9000"}
