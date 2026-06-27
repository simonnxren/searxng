# Setup — Self-Hosted Firecrawl Web Extract Backend

Deploys [Firecrawl](https://github.com/firecrawl/firecrawl) as Hermes' `web_extract`
backend, with a **patchright** stealth swap and an optional **Docling** PDF sidecar.
Decision rationale: [`../docs/ideas/hermes-web-extract-backend.md`](../docs/ideas/hermes-web-extract-backend.md).

> **Why a clone, not a prebuilt image?** The stealth swap modifies Firecrawl's render
> microservice source (`apps/playwright-service-ts`), so the service is built from a local
> clone. Everything else uses Firecrawl's standard self-host compose.

## Prerequisites

- Docker + Docker Compose, **≥8 GB RAM recommended** (4 GB is the OOM-prone floor).
- The SearXNG stack in [`../searxng/`](../searxng/) already running on `127.0.0.1:8080`.
- Node + npm (only to run `apply-patchright.sh`; the build itself runs in Docker).

## 1. Clone Firecrawl

```bash
# Anywhere outside this repo (or as a sibling dir). Example:
git clone https://github.com/firecrawl/firecrawl.git ~/firecrawl
```

## 2. Configure Firecrawl's environment

Follow Firecrawl's own `SELF_HOST.md` to create its `.env` (typically copy
`apps/api/.env.example` → `.env`), then **add/adjust** the variables from section **(A)**
of [`.env.example`](.env.example) in this directory:

- `PORT=3002`, `USE_DB_AUTHENTICATION=false`
- `PLAYWRIGHT_MICROSERVICE_URL=http://playwright-service:3000/scrape` (leave as-is)
- `SEARXNG_ENDPOINT=http://host.docker.internal:8080` (reuse this repo's SearXNG)
  - **Linux:** add `extra_hosts: ["host.docker.internal:host-gateway"]` to the `api`
    (and `worker`, if present) services in Firecrawl's `docker-compose.yml`, or use your
    host LAN IP.
- Leave `PROXY_*` **blank** for now (added in Escalation only if needed).

## 3. Apply the patchright stealth swap

```bash
# from this directory:
./apply-patchright.sh ~/firecrawl
git -C ~/firecrawl diff -- apps/playwright-service-ts   # review!
```

The script adds the `patchright` dependency and rewrites `from 'playwright'` →
`from 'patchright'` in the render service. If your Firecrawl version imports differently,
do it manually:

1. `cd ~/firecrawl/apps/playwright-service-ts && npm install patchright`
2. In the service source, change the Playwright import to patchright, e.g.
   `import { chromium } from 'patchright'` (patchright mirrors the Playwright API).
3. **(Recommended, for max evasion)** launch real Chrome headed under xvfb:
   - in the launch options: `chromium.launch({ channel: 'chrome', headless: false })`
   - install Chrome in the service image and start it via `xvfb-run` (add to its
     Dockerfile/CMD). Headless still works with most stealth if you skip this.

## 4. Start Firecrawl

```bash
cd ~/firecrawl
docker compose build playwright-service
docker compose up -d
# services: api (:3002), playwright-service (:3000), redis, rabbitmq, postgres
```

On a 4 GB host, set `BROWSER_POOL_SIZE=2` and `CRAWL_CONCURRENT_REQUESTS=3` in `.env`
first (see [`.env.example`](.env.example) section A).

## 5. (Optional) Start the Docling PDF sidecar

Only needed for **scanned/image** PDFs — born-digital PDFs and Office docs are parsed by
Firecrawl directly. Add this when a scanned PDF comes back empty.

```bash
# from this directory:
docker compose -f docker-compose.docling.yml up -d
curl -s http://127.0.0.1:5001/health
```

Routing scanned PDFs to Docling means putting a tiny content-type branch **in front of**
Firecrawl's `/v2/scrape` (out of MVP scope): if the response markdown is empty and the
URL is a PDF, call Docling `POST /v1/convert/source` (`to_formats=["md"]`, EasyOCR) and
wrap the result into Firecrawl's `{success, data:{markdown, metadata}}` shape. Keep
born-digital docs on Firecrawl's fast path.

## 6. Wire Hermes

Merge the `web:` block from [`hermes-config.example.yaml`](hermes-config.example.yaml)
into Hermes' `config.yaml`, and set (section B of [`.env.example`](.env.example)):

```bash
FIRECRAWL_API_URL=http://127.0.0.1:3002
SEARXNG_URL=http://127.0.0.1:8080
USE_DB_AUTHENTICATION=false
# FIRECRAWL_API_KEY=...   # only if you set TEST_API_KEY on Firecrawl
```

No adapter is required — Firecrawl natively serves `POST /v2/scrape`, which is exactly what
Hermes' Firecrawl SDK calls.

## 7. Verify

```bash
# from this directory:
./verify.sh
# or target a known-hostile site:
CLOUDFLARE_URL=https://site-you-know-blocks-bots.example ./verify.sh
```

Expect PASS for the cooperative page and born-digital PDF immediately. A Cloudflare **FAIL
before proxies is normal** (see below). Scanned PDF needs the Docling router.

## Escalation — hostile sites

Anti-bot is a bolt-on, applied in order of effort:

1. **patchright** (done in step 3) — defeats fingerprint/CDP detection. Free, OSS.
2. **Residential proxies** — defeat IP-reputation blocks. Set in Firecrawl's `.env`:
   ```bash
   PROXY_SERVER=http://pool-host:port
   PROXY_USERNAME=...
   PROXY_PASSWORD=...
   ```
   **Paid, not OSS** — the one non-free dependency. Add only when step 1 isn't enough.
3. **`nodriver` / `zendriver` sidecar** — for Akamai/DataDome/Turnstile-hard targets that
   patchright misses. Run as a separate Python CDP service and fall back to it for the few
   routes that still block. Last resort; most targets never need it.

## Maintenance notes

- The patchright swap is a **fork delta**: re-apply/re-test after each Firecrawl upgrade.
  Keep the change minimal (dependency + import + launch flags) to ease rebasing.
- All binds stay on `127.0.0.1` (matching the SearXNG posture). Don't expose publicly
  without a reverse proxy + auth.
- AGPL: fine for personal/internal. Revisit if you ever network-serve this to third parties.
