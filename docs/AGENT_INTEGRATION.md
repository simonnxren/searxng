# AI Agent Integration Guide — SearXNG

How to wire AI agents (LLM tools, MCP servers, autonomous workers) into the local SearXNG instance running on this host.

> **Scope:** this repo now defaults to a localhost-only deployment on this PC. No auth, no TLS, no API keys. To expose it to LAN or Tailscale, intentionally change `SEARXNG_HOST` in `searxng/.env` and add firewall/proxy controls.

---

## 1. Endpoints

| From the agent runs on... | URL |
|---|---|
| This host (loopback) | `http://127.0.0.1:8080` |
| Same LAN | Disabled by default. Set `SEARXNG_HOST=0.0.0.0` or a specific LAN IP in `searxng/.env` only if needed. |
| Tailscale | Disabled by default. Bind to the Tailscale IP only if the tailnet ACLs allow this service. |

Pick the highest-privacy reachable one. For agents running on this PC, use loopback.

There is **no authentication** in SearXNG itself. Do not add `basic_auth` headers unless you put a reverse proxy with Basic Auth in front of the service.

---

## 2. Endpoint reference

### `GET /search`

The only endpoint an agent needs. Returns JSON when `format=json` is set. The tracked template at `searxng/core-config/settings.example.yml` enables JSON, and this PC has an ignored runtime copy at `searxng/core-config/settings.yml`.

**Required parameters:**

| Param | Type | Description |
|---|---|---|
| `q` | string | The query. URL-encode it. Empty JSON/API queries return HTTP 400, so validate before calling. |
| `format` | `json` | Mandatory for programmatic use. Without it you get HTML. |

**Useful optional parameters:**

| Param | Example | Notes |
|---|---|---|
| `categories` | `general`, `news`, `science`, `it` | Restricts the engine fan-out. For the category tabs listed here, only engines currently enabled in the curated pool respond — see section 5 for the exact mapping. (Non-tab categories like `packages` behave differently and can activate disabled engines; avoid them unless you know what you're doing.) |
| `engines` | `google,bing,brave` | Comma-separated. Overrides the default engine pool **and bypasses `disabled: true`**, so useful for pulling in specific disabled engines. Use sparingly — pinning engines defeats the resilience of the curated pool. |
| `language` | `en`, `en-US`, `de`, `auto` | Result language. Defaults to `en` per [settings.example.yml](../searxng/core-config/settings.example.yml). |
| `time_range` | `day`, `week`, `month`, `year` | Recency filter. |
| `safesearch` | `0`, `1`, `2` | Off / moderate / strict. |
| `pageno` | `1`, `2`, ... | Pagination, capped at 5 (`max_page` in settings). |

**Example:**
```
GET /search?q=transformer+attention&categories=science&format=json
```

---

## 3. Response schema

```json
{
  "query": "transformer attention",
  "number_of_results": 0,
  "results": [
    {
      "url": "https://arxiv.org/abs/...",
      "title": "Dilated Neighborhood Attention Transformer",
      "content": "We present a hierarchical attention mechanism...",
      "engine": "arxiv",
      "score": 1.0,
      "category": "science",
      "publishedDate": "2024-...",
      "thumbnail": null
    }
  ],
  "answers": [],
  "corrections": [],
  "infoboxes": [],
  "suggestions": [],
  "unresponsive_engines": [["brave", "SearxEngineTooManyRequests"]]
}
```

**Fields the agent should care about:**

- `results[]` — the main feed. Always rank-ordered by `score` descending. Slice the top N for the LLM context.
- `answers[]` — direct answers (calculator, unit converter, currency, time zone). Show before web results.
- `infoboxes[]` — Wikipedia/Wikidata structured cards. Useful for entity queries.
- `unresponsive_engines[]` — engines that failed this query, as `[[engine_name, error_token], ...]`. The error token is an internal class name (e.g. `SearxEngineTooManyRequests`, `Timeout`, `HTTP error`), not a human-readable sentence — **match on engine name only**, never on the error string. Persistent failures (same engine across many queries) mean the engine is being blocked at the source.

**`number_of_results`** is unreliable across engines — use `len(results)` instead.

---

## 4. Drop-in clients

### Python (httpx, async)

```python
import httpx

SEARXNG_URL = "http://127.0.0.1:8080"

async def search(query: str, n: int = 5, category: str = "general") -> list[dict]:
    """Returns up to n results: [{url, title, content, engine, score}, ...]."""
    async with httpx.AsyncClient(timeout=15.0) as c:
        r = await c.get(
            f"{SEARXNG_URL}/search",
            params={"q": query, "format": "json", "categories": category},
        )
        r.raise_for_status()
        return r.json()["results"][:n]
```

### Python (sync, requests)

```python
import requests

def search(query: str, n: int = 5) -> list[dict]:
    r = requests.get(
        "http://127.0.0.1:8080/search",
        params={"q": query, "format": "json"},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()["results"][:n]
```

### MCP tool (FastMCP / Claude Desktop)

```python
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("websearch")
SEARXNG = "http://127.0.0.1:8080"

@mcp.tool()
async def search_web(query: str, num_results: int = 5, category: str = "general") -> str:
    """
    Search the web using a private SearXNG instance.

    Args:
        query: The search query.
        num_results: Number of results to return (default 5, max 20).
        category: 'general' for web, 'news' for recent events, 'science' for
                  arxiv/semantic-scholar, 'it' for github/stackoverflow/mdn/pypi.

    Returns:
        Formatted result list with title, URL, and snippet.
    """
    async with httpx.AsyncClient(timeout=15.0) as c:
        r = await c.get(
            f"{SEARXNG}/search",
            params={"q": query, "format": "json", "categories": category},
        )
        r.raise_for_status()
        results = r.json().get("results", [])[:num_results]

    if not results:
        return "No results found."
    return "\n\n".join(
        f"**{i+1}. {item['title']}**\n{item['url']}\n{item.get('content', '')}"
        for i, item in enumerate(results)
    )
```

### OpenAI / Anthropic tool definition

```python
TOOL_SPEC = {
    "name": "search_web",
    "description": (
        "Search the live web. Use whenever the user asks about current events, "
        "recent releases, prices, schedules, or factual claims that may have "
        "changed since model training. Prefer this over guessing."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search query."},
            "mode": {
                "type": "string",
                "enum": ["web", "news", "docs", "academic"],
                "description": (
                    "web for broad search; news for recent events; docs for "
                    "official product/library documentation; academic for papers."
                ),
                "default": "web",
            },
            "site": {
                "type": "string",
                "description": "Optional domain to constrain docs/web searches, e.g. fastapi.tiangolo.com.",
            },
        },
        "required": ["query"],
    },
}
```

Map those modes to SearXNG parameters in your client:

| Mode | SearXNG params | Query rewrite |
|---|---|---|
| `web` | `categories=general` | Use the user's query as written. |
| `news` | `categories=news`, usually `time_range=day` or `week` | Include proper nouns and date-sensitive terms. |
| `docs` | `categories=general` | Prefer official docs terms; if `site` is set, prepend `site:{site}`. |
| `academic` | `categories=science` | Prefer exact paper title, author, year, `arxiv`, DOI, or venue terms. |

### LangChain

```python
from langchain_community.utilities import SearxSearchWrapper

search = SearxSearchWrapper(
    searx_host="http://127.0.0.1:8080",
    k=5,
)
results = search.run("anthropic claude")
```

### n8n

`SearXNG Tool` node, base URL `http://127.0.0.1:8080` when n8n runs on this PC. No API key field needed — leave blank.

### Open WebUI

Admin Settings → Web Search:
- Engine: `searxng`
- Query URL: `http://127.0.0.1:8080/search?q=<query>&format=json`
- Result Count: `5`

---

## 5. Best practices

### Choose the right category

The curated engine pool fans out differently per category. Don't pin `engines=...` by default — let category routing pick the best mix, then refine the query if ranking is noisy:

| Need | Use |
|---|---|
| Open-ended web search | `categories=general` (google, bing, startpage, duckduckgo, brave, wikipedia) |
| Recent events / news | `categories=news` (google news, bing news) |
| Official docs / library usage | `categories=general` plus `official docs` or `site:docs-domain.example` |
| Academic papers, citations | `categories=science` with exact-title/author/year terms |
| Package, repository, or Q&A search | `categories=it` (github, stackoverflow, mdn, pypi) |

You can also combine: `categories=general,news`.

> **Not supported in this deployment:** `categories=images`, `videos`, `music`, `map`, `files`, `social media`, `dictionaries`. Every image/video/etc. engine is `disabled: true` in our curated pool, so these return zero results. If you need image search, activate a specific engine explicitly via `engines=bing+images` (or similar) — but expect that engine to get rate-limited quickly under automated use.

### Compose better queries

The search quality issue is usually query routing, not SearXNG availability. Use these patterns before changing engines:

| Task | Better query pattern | Notes |
|---|---|---|
| Official framework docs | `site:fastapi.tiangolo.com dependency injection` | Use `categories=general`; the `it` category can over-weight StackOverflow, MDN, Docker Hub, and GitHub. |
| Product/vendor docs | `site:docs.anthropic.com prompt caching` or `Anthropic prompt caching official docs` | Prefer a `site:` filter when the docs domain is known. |
| Recent news | `company/product/event keywords`, `time_range=day|week`, `categories=news` | Run separate searches for separate claims. |
| Academic paper lookup | `"Attention Is All You Need" Vaswani 2017 arxiv` | Exact title/author/year beats broad concept queries. |
| Broad academic survey | `retrieval augmented generation survey 2025 arxiv` | Expect noisier ranking; inspect more results or re-query with specific venues/authors. |

If a query returns plausible but off-target results, rewrite once with a domain, title, author, product name, or year before retrying the same broad query.

### Cap result count

The default response can include dozens of results. For LLM context efficiency, slice to **5** for web/news/docs and **8-10** for academic search where ranking is noisier. Each result already contains a `content` snippet — re-fetching the URL with an HTTP client is rarely needed unless the agent needs full-page content.

### Set a sensible timeout

15s is the right ceiling. SearXNG's per-engine timeout is 3s and it returns whatever's ready. A response in <1s is normal; >5s usually means an engine fan-out is waiting on a slow source.

### Handle `unresponsive_engines` gracefully

It's normal for one or two engines to fail per query. If your agent logs these, **deduplicate by engine name** — the same engine appearing across many queries is the only signal that matters.

```python
# ok pattern
results = data.get("results", [])
if not results and data.get("unresponsive_engines"):
    # All engines failed — likely a transient outage. Retry once after 30s.
    ...
```

### Don't spam

A single agent on the LAN won't trip rate limits, but tight loops (one query every <500ms) will get **upstream** engines (Brave, DDG) to suspend the IP for a few minutes. The curated pool absorbs single-engine suspensions, but burst-querying all engines simultaneously will degrade quality. Add a small backoff (250ms+) between calls in tight automation.

### Cache aggressively when you can

SearXNG itself doesn't cache results. If your agent makes the same query repeatedly (e.g. RAG retrieval over a stable set of topics), put a small TTL cache (10-60 min) in front of the search call.

---

## 6. Tool description tips for LLMs

The single biggest quality lever is the natural-language description the LLM sees for the tool. Be explicit about **when** to use it, not just **what** it does:

> **Good:** "Search the live web. Use whenever the user asks about current events, recent releases, prices, schedules, or any factual claim you can't verify from your training data. Prefer this over guessing."

> **Bad:** "Performs web searches via SearXNG."

For multi-step agents, also describe **how to compose queries**:

> "Write the query as a human would type it into a search box: keywords and proper nouns, no filler words. For multi-part questions, run separate searches for each part rather than one combined query."

Also describe the mode behavior:

> "For official documentation, prefer `mode=docs` with a `site` value when the docs domain is known. For academic papers, prefer exact titles, author names, years, arXiv IDs, or DOI terms. If results are off-target, rewrite the query once with a domain or exact title before giving up."

---

## 7. Error reference

| Symptom | Cause | Fix |
|---|---|---|
| `HTTP 403` on `/search?format=json` | `json` not in `search.formats` | The tracked template enables it. If this returns, compare the ignored runtime `searxng/core-config/settings.yml` with [settings.example.yml](../searxng/core-config/settings.example.yml). |
| `HTTP 429` | You're hammering SearXNG's own limiter (only relevant if `limiter: true` is ever flipped on) | Current local config uses `limiter: false`; if you enable it, keep Valkey running. |
| Empty `results`, large `unresponsive_engines` | All upstream engines blocked or transient outage | Retry once. If persistent, check `docker compose logs core` and consider disabling the worst offender. |
| Connection refused | Container not running or unhealthy | `docker compose ps` should show `(healthy)`. If not, `docker compose logs core`. |
| Slow (>10s) responses | One engine is timing out and the fan-out waits | Tune per-engine `timeout` in settings.yml, or remove the offender. |

---

## 8. Health check from the agent side

A lightweight liveness probe the agent can run on startup:

```python
async def searxng_alive() -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.get("http://127.0.0.1:8080/healthz")
            return r.status_code == 200
    except Exception:
        return False
```

Or just hit `/search?q=ping&format=json` and check for `HTTP 200`.

---

## 9. Verified behavior

Re-run these after changing `.env`, networking, or engine settings:

```bash
docker compose --project-directory searxng -f searxng/docker-compose.yml ps
curl "http://127.0.0.1:8080/healthz"
curl "http://127.0.0.1:8080/search?q=ping&format=json"
```

Last verified on this PC, 2026-06-23 America/Vancouver:

- `core` was healthy and bound to `127.0.0.1:8080`; `valkey` was up on the Docker network.
- `/healthz` returned `HTTP 200`.
- `/search?q=Python%20programming%20language&categories=general&format=json` returned `HTTP 200` with results.
- `brave` may appear in `unresponsive_engines` when it rate-limits this IP; results still return from the remaining engines.
- Empty JSON searches returned `HTTP 400` with `{"error": "No query"}`.

Do not keep hard-coded LAN or Tailscale IPs here unless they were verified on the current network.
