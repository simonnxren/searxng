"""Live smoke test (T2): drive the adapter through the Firecrawl Python SDK.

Confirms the adapter is wire-compatible with the exact client Hermes uses. Env-gated — run on
a host with the adapter running and `pip install firecrawl-py`:

    FIRECRAWL_API_URL=http://127.0.0.1:3002 python smoke_sdk.py

The SDK surface differs across firecrawl-py versions; adjust the call if your version differs.
"""

import os
import sys


def _markdown(result: object) -> str | None:
    # Handle both dict-style and object-style SDK returns.
    if isinstance(result, dict):
        data = result.get("data") or result
        return data.get("markdown") if isinstance(data, dict) else None
    data = getattr(result, "data", result)
    return getattr(data, "markdown", None)


def main() -> int:
    from firecrawl import FirecrawlApp  # firecrawl-py

    api_url = os.environ.get("FIRECRAWL_API_URL", "http://127.0.0.1:3002")
    api_key = os.environ.get("FIRECRAWL_API_KEY", "local")
    app = FirecrawlApp(api_url=api_url, api_key=api_key)

    result = app.scrape_url("https://example.com", params={"formats": ["markdown"]})
    markdown = _markdown(result)
    print(f"markdown chars: {len(markdown or '')}")
    return 0 if markdown else 1


if __name__ == "__main__":
    sys.exit(main())
