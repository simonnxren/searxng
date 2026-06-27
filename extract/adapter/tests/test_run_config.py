"""Unit tests for the pure Crawl4AI run-config kwargs derivation (T3)."""

from app.mapper import CrawlOptions, run_config_kwargs


def test_empty_options_yield_no_kwargs() -> None:
    assert run_config_kwargs(CrawlOptions(url="https://example.com")) == {}


def test_exclude_tags() -> None:
    kw = run_config_kwargs(CrawlOptions(url="u", excluded_tags=["nav", "footer"]))
    assert kw["excluded_tags"] == ["nav", "footer"]


def test_include_tags_become_css_selector() -> None:
    kw = run_config_kwargs(CrawlOptions(url="u", css_selector="article, main"))
    assert kw["css_selector"] == "article, main"


def test_timeout_maps_to_page_timeout_ms() -> None:
    kw = run_config_kwargs(CrawlOptions(url="u", page_timeout_ms=15000))
    assert kw["page_timeout"] == 15000


def test_wait_for_ms_maps_to_delay_seconds() -> None:
    kw = run_config_kwargs(CrawlOptions(url="u", wait_for_ms=2500))
    assert kw["delay_before_return_html"] == 2.5
