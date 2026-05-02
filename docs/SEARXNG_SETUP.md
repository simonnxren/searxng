# SearXNG: Self-Hosted Web Search for AI Agents

A complete guide to deploying SearXNG as a private, safe search backend for AI agents and workflows.

---

## Table of Contents

1. [What is SearXNG?](#1-what-is-searxng)
2. [Architecture Overview](#2-architecture-overview)
3. [Prerequisites](#3-prerequisites)
4. [Installation: Docker Compose (Recommended)](#4-installation-docker-compose-recommended)
5. [Configuration: settings.yml Deep Dive](#5-configuration-settingsyml-deep-dive)
6. [Engine Selection for AI Use](#6-engine-selection-for-ai-use)
7. [Enabling the JSON API](#7-enabling-the-json-api)
8. [Reverse Proxy Setup (Nginx)](#8-reverse-proxy-setup-nginx)
9. [Rate Limiting and Valkey](#9-rate-limiting-and-valkey)
10. [Integrating with AI Agents](#10-integrating-with-ai-agents)
11. [Security Best Practices](#11-security-best-practices)
12. [Privacy Best Practices](#12-privacy-best-practices)
13. [Troubleshooting](#13-troubleshooting)

---

## 1. What is SearXNG?

SearXNG is a free, open-source **privacy-respecting metasearch engine**. Instead of querying search engines directly (exposing your IP and identity), it fans out your query to 70+ search engines simultaneously, aggregates results, and strips all tracking.

**Why use it as an AI agent backend:**
- No API keys required for most engines
- JSON API out of the box (once enabled)
- Aggregated, diverse results from multiple sources
- No per-query cost (unlike Bing Search API, SerpAPI, etc.)
- Fully self-controlled — no third-party data leakage

---

## 2. Architecture Overview

```
AI Agent / LLM Tool
        │
        │ HTTP GET /search?q=...&format=json
        ▼
  ┌─────────────────┐
  │  Reverse Proxy  │  (Nginx / Caddy — handles TLS, auth)
  └────────┬────────┘
           │
  ┌────────▼────────┐
  │    SearXNG      │  (Docker container, port 8080)
  └────────┬────────┘
           │  fans out queries
  ┌────────▼─────────────────────────────────┐
  │  Brave · DuckDuckGo · Startpage · etc.   │
  └──────────────────────────────────────────┘

  ┌─────────────────┐
  │  Valkey/Redis   │  (rate-limit state, result cache)
  └─────────────────┘
```

For local AI stacks (no public exposure), the reverse proxy is optional. For any VPS or networked deployment, it is mandatory.

---

## 3. Prerequisites

| Requirement | Notes |
|---|---|
| Docker + Docker Compose v2 | `docker compose` (not `docker-compose`) |
| 512 MB RAM minimum | 2 GB+ recommended for multi-engine queries |
| ~300 MB disk | For the Docker image |
| Stable outbound internet | SearXNG queries live search engines |
| (Optional) Domain + TLS cert | Required for remote/multi-user access |

Install Docker on Ubuntu/Debian:
```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
# log out and back in
```

---

## 4. Installation: Docker Compose (Recommended)

> **Important:** The legacy [`searxng/searxng-docker`](https://github.com/searxng/searxng-docker) repo is **deprecated**. The current official method ("compose instancing") pulls templates directly from the main `searxng/searxng` repository.

### Step 1 — Create the environment

```bash
mkdir -p ./searxng/core-config/
cd ./searxng/

curl -fsSL \
  -O https://raw.githubusercontent.com/searxng/searxng/master/container/docker-compose.yml \
  -O https://raw.githubusercontent.com/searxng/searxng/master/container/.env.example

cp -i .env.example .env
```

### Step 2 — Review the compose file

The official `docker-compose.yml` defines two services:

| Service | Container name | Purpose |
|---|---|---|
| `core` | `searxng-core` | The SearXNG application (port 8080) |
| `valkey` | `searxng-valkey` | Redis-compatible store for the limiter |

It does **not** include a reverse proxy — add Nginx/Caddy yourself for any networked deployment. The container ships with **Granian** as the application server (no uWSGI).

### Step 3 — Configure `.env`

Edit `.env` to control bind address, port, and image version:

```bash
# .env
SEARXNG_VERSION=latest

# Bind to localhost ONLY for local AI agent use (not exposed to LAN)
SEARXNG_HOST=127.0.0.1

SEARXNG_PORT=8080
```

> **Security note:** the default in `.env.example` is `[::]` (all interfaces). For a local-only AI agent setup, set `SEARXNG_HOST=127.0.0.1`. Only use `[::]` or `0.0.0.0` when exposing the service intentionally behind a reverse proxy.

### Step 4 — Start the services

```bash
docker compose up -d
docker compose logs -f core
```

On first start, SearXNG creates `core-config/settings.yml` with safe defaults. Visit `http://localhost:8080` to verify the UI loads.

### Step 5 — Generate a secret key

The default `secret_key` is `ultrasecretkey` — replace it before any non-local use:

```bash
docker compose down
sed -i "s|ultrasecretkey|$(openssl rand -hex 32)|g" core-config/settings.yml
docker compose up -d
```

### Resulting directory structure

```
./searxng/
├── core-config/
│   ├── settings.yml
│   ├── limiter.toml       (create this manually if needed)
│   └── favicons.toml      (optional)
├── .env
├── .env.example
└── docker-compose.yml
```

---

## 5. Configuration: settings.yml Deep Dive

The main config file lives at `./searxng/core-config/settings.yml`. Most of these fields are also configurable via `SEARXNG_*` environment variables in `.env` (preferred for container deployments).

```yaml
use_default_settings: true   # inherit defaults, only override what you need

general:
  debug: false
  instance_name: "My Private Search"
  privacypolicy_url: false
  donation_url: false
  contact_url: false
  enable_metrics: false       # disable metrics for privacy
  open_metrics: ''            # empty = /metrics endpoint disabled

server:
  secret_key: "REPLACE_WITH_GENERATED_KEY"   # or set via $SEARXNG_SECRET
  # port and bind_address are overridden by $SEARXNG_PORT and $SEARXNG_BIND_ADDRESS
  base_url: false             # set to "https://search.example.com/" when behind a proxy
  limiter: true               # true for shared/VPS, false for purely local single-user
  public_instance: false      # IMPORTANT: keep false for private use
  image_proxy: true           # proxy images through SearXNG (no direct calls to CDNs)
  method: "POST"              # POST is more private; GET is easier to debug
  default_http_headers:
    X-Content-Type-Options: nosniff
    X-Robots-Tag: noindex, nofollow
    Referrer-Policy: no-referrer

ui:
  static_use_hash: true
  default_locale: ""          # empty = autodetect from browser
  query_in_title: false       # don't leak query in browser tab title
  default_theme: simple

search:
  safe_search: 0              # 0=off, 1=moderate, 2=strict
  autocomplete: ""            # disable autocomplete to prevent query leakage
  favicon_resolver: ""        # disable third-party favicon fetching
  default_lang: "auto"
  ban_time_on_fail: 5
  max_ban_time_on_fail: 120
  formats:
    - html
    - json                    # REQUIRED for AI agent API access

outgoing:
  request_timeout: 6.0        # seconds per engine request
  max_request_timeout: 15.0
  useragent_suffix: ""
  pool_connections: 100
  pool_maxsize: 20
  # Optional: route outgoing queries through a proxy
  # proxies:
  #   all://:
  #     - socks5://user:pass@proxy-host:1080

valkey:
  # Required when server.limiter is true
  url: valkey://searxng-valkey:6379/0
```

### Enable Valkey for the limiter

The config block is `valkey:` (not `redis:`), and the URL scheme is `valkey://`. The hostname `searxng-valkey` matches the container name in the official compose file.

```yaml
server:
  limiter: true

valkey:
  url: valkey://searxng-valkey:6379/0
```

You can also set this via env: `SEARXNG_VALKEY_URL=valkey://searxng-valkey:6379/0`.

---

## 6. Engine Selection for AI Use

### The "IP Reputation" Problem

Google and Bing aggressively block VPS IP ranges. For AI agent workloads (many automated queries), these engines will return CAPTCHAs or empty results quickly.

### Recommended Engine Profile

For a reliable AI agent backend, prefer engines that don't aggressively block automated use:

```yaml
engines:
  # --- Reliable for automated use ---
  - name: brave
    engine: brave
    shortcut: br
    categories: [general, web]
    disabled: false

  - name: duckduckgo
    engine: duckduckgo
    shortcut: ddg
    categories: [general, web]
    disabled: false

  - name: startpage
    engine: startpage
    shortcut: sp
    categories: [general, web]
    disabled: false

  - name: wikipedia
    engine: wikipedia
    shortcut: wp
    categories: [general]
    disabled: false

  - name: arxiv
    engine: arxiv
    shortcut: arx
    categories: [science]
    disabled: false

  # --- Disable these on VPS (high CAPTCHA rate) ---
  - name: google
    disabled: true

  - name: bing
    disabled: true

  - name: google news
    disabled: true
```

To use `use_default_settings: true` cleanly, only list overrides — don't repeat the full engine list.

---

## 7. Enabling the JSON API

This is the most critical step for AI agent integration.

In `settings.yml`:

```yaml
search:
  formats:
    - html
    - json
```

**Verify it works:**

```bash
curl "http://localhost:8080/search?q=claude+ai&format=json" | python3 -m json.tool | head -60
```

**Expected JSON response structure:**

```json
{
  "query": "claude ai",
  "number_of_results": 10,
  "results": [
    {
      "url": "https://...",
      "title": "...",
      "content": "...",
      "engine": "brave",
      "score": 1.0,
      "category": "general",
      "publishedDate": null
    }
  ],
  "answers": [],
  "corrections": [],
  "infoboxes": [],
  "suggestions": [],
  "unresponsive_engines": []
}
```

**Useful query parameters:**

| Parameter | Values | Notes |
|---|---|---|
| `q` | any string | the search query |
| `format` | `json`, `html`, `csv`, `rss` | must be in `settings.yml` |
| `categories` | `general`, `news`, `images`, `science` | filter by category |
| `engines` | `brave,duckduckgo` | comma-separated, override per request |
| `lang` | `en`, `zh`, `de`, etc. | result language |
| `time_range` | `day`, `week`, `month`, `year` | recency filter |
| `safesearch` | `0`, `1`, `2` | off / moderate / strict |
| `pageno` | `1`, `2`, ... | pagination |

**Example: recent news in JSON**

```bash
curl "http://localhost:8080/search?q=LLM+research&categories=news&time_range=week&format=json"
```

---

## 8. Reverse Proxy Setup (Nginx)

Required for any remote or multi-user deployment. Skip for pure localhost use.

### Nginx config

```nginx
# /etc/nginx/sites-available/searxng
server {
    listen 80;
    server_name search.yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name search.yourdomain.com;

    ssl_certificate     /etc/letsencrypt/live/search.yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/search.yourdomain.com/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_ciphers         HIGH:!aNULL:!MD5;

    # Pass real client IP to SearXNG limiter
    set_real_ip_from    127.0.0.1;
    real_ip_header      X-Forwarded-For;
    real_ip_recursive   on;

    location / {
        proxy_pass         http://127.0.0.1:8080;
        proxy_set_header   Host              $host;
        proxy_set_header   X-Real-IP         $remote_addr;
        proxy_set_header   X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;

        # Security headers
        add_header X-Content-Type-Options nosniff;
        add_header X-Frame-Options DENY;
        add_header X-XSS-Protection "1; mode=block";
        add_header Referrer-Policy no-referrer;
    }
}
```

### Optional: HTTP Basic Auth for API access control

```nginx
location /search {
    auth_basic           "Private Search API";
    auth_basic_user_file /etc/nginx/.htpasswd;
    proxy_pass           http://127.0.0.1:8080;
    # ... same proxy headers
}
```

Generate password: `htpasswd -c /etc/nginx/.htpasswd agent_user`

---

## 9. Rate Limiting and Valkey

### Why Valkey (Redis) is required

The built-in SearXNG limiter is stateful — it tracks per-IP request counts across all uWSGI worker processes. Without Valkey, the limiter cannot share state between workers and effectively doesn't function.

### Limiter config (`core-config/limiter.toml`)

The actual section structure (verified against the upstream default):

```toml
[botdetection]

ipv4_prefix = 32
ipv6_prefix = 48

# IPs/networks of trusted reverse proxies. Required for SearXNG to read the
# real client IP from X-Forwarded-For / X-Real-IP headers.
trusted_proxies = [
  '127.0.0.0/8',
  '::1',
  # '172.16.0.0/12',   # uncomment if behind a Docker-network proxy
  # '10.0.0.0/8',      # uncomment for LAN reverse proxy
]

[botdetection.ip_limit]

# Don't rate-limit link-local addresses (LANs)
filter_link_local = false

# Require a token in the request to prove a real browser session.
# Set false for AI agents that hit /search directly with no prior page load.
link_token = false

[botdetection.ip_lists]

# Whitelisted IPs/networks — bypass all rate limits and bot checks
pass_ip = [
  # '192.168.0.0/16',
  # '172.16.0.0/12',   # Docker bridge network
]

# Blacklisted IPs — always blocked
block_ip = []

# Trust the SearXNG project's own monitoring IPs (e.g. check.searx.space)
pass_searxng_org = true
```

**Key correction vs. earlier drafts of this guide:** there is no `[real_ip]` section. Trusted proxy lists go under `[botdetection]` as `trusted_proxies`; pass/block lists go under `[botdetection.ip_lists]`.

For **local-only single-user** deployment where rate limiting is unnecessary, simply set in `settings.yml`:

```yaml
server:
  limiter: false
```

---

## 10. Integrating with AI Agents

### Base URL pattern

```
http://localhost:8080/search?q={query}&format=json
```

---

### Open WebUI

Open WebUI requires a **full query URL template** with a `<query>` placeholder, not just a base URL.

In Open WebUI settings → **Admin Settings** → **Web Search**:
- Web Search Engine: `searxng`
- SearXNG Query URL: `http://searxng-core:8080/search?q=<query>&format=json`
- Result Count: `5` (recommended for context window efficiency)

The `&format=json` segment is mandatory — without `json` in `search.formats` of `settings.yml`, Open WebUI will get a 403 Forbidden.

If you need extra parameters:
```
http://searxng-core:8080/search?q=<query>&language=auto&safesearch=0&categories=general,news&format=json
```

Equivalent environment variables (Open WebUI compose):
```yaml
environment:
  - ENABLE_WEB_SEARCH=true
  - WEB_SEARCH_ENGINE=searxng
  - SEARXNG_QUERY_URL=http://searxng-core:8080/search?q=<query>&format=json
```

If running via Docker Compose, attach Open WebUI to the same Docker network as SearXNG so it can resolve `searxng-core` by name:

```yaml
services:
  open-webui:
    networks:
      - ai-net
  core:                  # SearXNG core service
    networks:
      - ai-net

networks:
  ai-net:
```

---

### n8n

Use the built-in **SearXNG Tool** node in an AI Agent workflow:
- Base URL: `http://searxng-core:8080` (use the container name when n8n is on the same Docker network) or `http://localhost:8080`
- No API key required

Or use an **HTTP Request** node manually:
- Method: `GET`
- URL: `http://searxng-core:8080/search`
- Query Parameters: `q`, `format=json`, `categories=general`

---

### LangChain (Python)

```python
from langchain_community.utilities import SearxSearchWrapper

search = SearxSearchWrapper(
    searx_host="http://localhost:8080",
    k=5,                          # number of results
    engines=["brave", "duckduckgo"],
    categories="general",
)

results = search.run("latest developments in transformer architecture")
```

---

### LiteLLM

In `config.yaml`:

```yaml
model_list:
  - model_name: gpt-4o
    litellm_params:
      model: openai/gpt-4o

litellm_settings:
  success_callback: []

tools:
  - type: searxng_search
    searxng_base_url: "http://localhost:8080"
```

---

### Direct HTTP (any language/framework)

```python
import httpx

async def web_search(query: str, num_results: int = 5) -> list[dict]:
    async with httpx.AsyncClient() as client:
        r = await client.get(
            "http://localhost:8080/search",
            params={
                "q": query,
                "format": "json",
                "categories": "general",
                "engines": "brave,duckduckgo",
                "time_range": "",
                "language": "en",
            },
            timeout=15.0,
        )
        r.raise_for_status()
        data = r.json()
        return data["results"][:num_results]
```

---

### MCP Tool (FastMCP / Claude Desktop)

```python
import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("websearch")

@mcp.tool()
async def search_web(query: str, num_results: int = 5) -> str:
    """Search the web using SearXNG. Returns titles, URLs, and snippets."""
    async with httpx.AsyncClient() as client:
        r = await client.get(
            "http://localhost:8080/search",
            params={"q": query, "format": "json", "engines": "brave,duckduckgo"},
            timeout=15.0,
        )
        results = r.json()["results"][:num_results]
    return "\n\n".join(
        f"**{item['title']}**\n{item['url']}\n{item.get('content', '')}"
        for item in results
    )
```

---

## 11. Security Best Practices

### Instance exposure

| Scenario | Recommended config |
|---|---|
| Local AI agent only | `127.0.0.1:8080:8080`, `limiter: false`, no proxy needed |
| Home network agents | `0.0.0.0:8080:8080` behind firewall, `limiter: true` |
| VPS / internet-facing | Nginx + TLS + Basic Auth, `public_instance: false`, `limiter: true` |

### Checklist

- [ ] Generate a unique `secret_key` with `openssl rand -hex 32` (or `SEARXNG_SECRET=...` in `.env`)
- [ ] Set `public_instance: false` in `settings.yml`
- [ ] Set `SEARXNG_HOST=127.0.0.1` in `.env` for local-only deployments (default `[::]` exposes to all interfaces)
- [ ] Use Nginx/Caddy for TLS on any networked deployment — never serve raw HTTP
- [ ] Add HTTP Basic Auth on the proxy if the endpoint is network-accessible
- [ ] Configure `trusted_proxies` in `limiter.toml` so the limiter sees real client IPs
- [ ] Firewall: block port 8080 directly; only allow through proxy
- [ ] Disable metrics: `enable_metrics: false` and `open_metrics: ''`
- [ ] Limit `search.formats` to only what you need (`html`, `json`)
- [ ] Keep `image_proxy: true` to avoid leaking to image CDNs
- [ ] Pin `SEARXNG_VERSION` in `.env` and update deliberately rather than always pulling `latest`
- [ ] Rotate `secret_key` periodically on shared instances

---

## 12. Privacy Best Practices

### Outgoing query privacy

SearXNG removes your IP from queries sent to engines — but your **server's IP** is visible to those engines. To maximize privacy:

**Option A: Route through a SOCKS5 proxy**

```yaml
outgoing:
  proxies:
    all://:
      - socks5://user:pass@proxy-host:1080
```

**Option B: Tor (maximum anonymity, slowest)**

```yaml
outgoing:
  proxies:
    all://:
      - socks5h://127.0.0.1:9050   # Tor SOCKS proxy
```

Note: Tor exit nodes are often blocked by Google/Bing. Combine with Brave/DDG engines.

### Engine privacy ranking

From most to least privacy-preserving for outgoing requests:

1. **Brave Search** — independent index, no Google/Bing dependency
2. **Startpage** — Google results but via Startpage's proxy
3. **DuckDuckGo** — independent + Bing-backed, no user tracking
4. **Mojeek** — fully independent index, UK-based
5. **Bing** — Microsoft-owned, logs queries tied to IP
6. **Google** — highest quality but most aggressive anti-bot + logging

### Disable autocomplete

Autocomplete sends partial queries to external services as you type:

```yaml
search:
  autocomplete: ""   # empty string = disabled
```

### Disable image proxy leaks

With `image_proxy: false`, browsers load images directly from CDNs (leaking the user's IP). Keep it `true`:

```yaml
server:
  image_proxy: true
```

---

## 13. Troubleshooting

### 403 Forbidden on `/search?format=json`

Add `json` to `search.formats` in `settings.yml` and restart the container.

### Empty results / all engines unresponsive

- Check outbound internet from the container: `docker exec searxng curl -s https://brave.com`
- Check if engines are rate-limited: look for `unresponsive_engines` in JSON response
- Switch to less-blocked engines (disable Google/Bing)

### `429 Too Many Requests` from search engines

- Reduce query frequency in your AI agent
- Rotate/add proxy in `outgoing.proxies`
- Disable high-block engines (Google, Bing) and rely on Brave/DDG

### Limiter blocking your AI agent

If your agent's IP is being blocked by SearXNG's own limiter:

Option 1 — Disable limiter for local use:
```yaml
server:
  limiter: false
```

Option 2 — Whitelist the agent's IP in `limiter.toml`:
```toml
[botdetection.ip_limit]
pass_ip = ["172.17.0.0/16"]   # Docker bridge network
```

### Valkey connection refused

The config block is `valkey:` (not `redis:`), the URL scheme is `valkey://`, and the hostname must match the container name in `docker-compose.yml`:

```yaml
valkey:
  url: valkey://searxng-valkey:6379/0
```

Or via env: `SEARXNG_VALKEY_URL=valkey://searxng-valkey:6379/0`.

### Container starts but returns 500

Check logs: `docker compose logs searxng`

Common cause: malformed `settings.yml` (YAML is whitespace-sensitive). Validate with:
```bash
python3 -c "import yaml; yaml.safe_load(open('searxng/settings.yml'))"
```

---

## Quick Reference

| Task | Command |
|---|---|
| Start | `docker compose up -d` |
| Stop | `docker compose down` |
| View logs | `docker compose logs -f core` |
| Restart after config change | `docker compose restart core` |
| Update images | `docker compose down && docker compose pull && docker compose up -d` |
| Shell into container | `docker compose exec -it --user root core /bin/sh -l` |
| Test JSON API | `curl "http://localhost:8080/search?q=test&format=json"` |
| Generate secret key | `openssl rand -hex 32` |
| Check engine health | `curl "http://localhost:8080/search?q=test&format=json" \| jq '.unresponsive_engines'` |

---

## Sources

- [SearXNG Official Documentation (2026.4.29)](https://docs.searxng.org/)
- [Step-by-step Installation](https://docs.searxng.org/admin/installation-searxng.html)
- [settings.yml Reference](https://docs.searxng.org/admin/settings/settings.html)
- [Limiter Documentation](https://docs.searxng.org/admin/searx.limiter.html)
- [Nginx Setup](https://docs.searxng.org/admin/installation-nginx.html)
- [Why use a private instance?](https://docs.searxng.org/own-instance.html)
- [Official Container Compose Template (searxng/searxng)](https://github.com/searxng/searxng/tree/master/container)
- [Installation: Container — SearXNG Docs](https://docs.searxng.org/admin/installation-docker.html)
- [Valkey Settings Reference](https://docs.searxng.org/admin/settings/settings_valkey.html)
- [SearXNG on VPS: avoiding rate-limiting](https://www.serverspan.com/en/blog/searxng-on-a-vps-how-to-run-private-search-without-getting-rate-limited-into-uselessness)
- [Architecting a Private Search Engine: Production Guide](https://cosmo-edge.com/engineering-searxng-guide-docker/)
- [SearXNG + AI Agents (askem.eu)](https://askem.eu/en/2026/04/07/searxng-donner-des-yeux-sur-le-web-a-ses-agents-ia/)
- [Run SearXNG Locally for AI (Medium)](https://medium.com/@gabrielrodewald/run-searxng-locally-to-keep-your-ai-data-private-free-create-custom-agentic-tools-e8f4b5592082)
- [LangChain SearxNG Integration](https://docs.langchain.com/oss/javascript/integrations/tools/searxng)
- [n8n SearXNG Tool](https://docs.n8n.io/integrations/builtin/cluster-nodes/sub-nodes/n8n-nodes-langchain.toolsearxng/)
- [LiteLLM SearXNG](https://docs.litellm.ai/docs/search/searxng)
- [Open WebUI SearXNG](https://docs.openwebui.com/features/chat-conversations/web-search/providers/searxng/)
