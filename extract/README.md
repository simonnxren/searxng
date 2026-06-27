# Web Extract Backend (Firecrawl + patchright + Docling)

This directory wires a **self-hosted, fully-OSS `web_extract` backend** for Hermes Agent,
alongside the SearXNG search backend in [`../searxng/`](../searxng/).

- **Engine:** self-hosted [Firecrawl](https://github.com/firecrawl/firecrawl) (AGPL-3.0) —
  natively speaks Hermes' Firecrawl `/v2/scrape` API, so **no adapter** is needed.
- **Stealth:** [patchright](https://github.com/Kaliiiiiiiiii-Vinyzu/patchright) (Apache-2.0),
  a drop-in for Playwright, swapped into Firecrawl's render microservice to handle
  bot-protected sites. Pair with residential proxies for hardened WAFs.
- **Documents:** [Docling](https://github.com/docling-project/docling) (MIT) as a CPU
  sidecar for **scanned/image PDFs** only — Firecrawl parses born-digital PDFs and Office
  docs (DOCX/XLSX/PPTX/ODT/RTF) locally.

The rationale and trade-offs live in the idea one-pager:
[`../docs/ideas/hermes-web-extract-backend.md`](../docs/ideas/hermes-web-extract-backend.md).

## How it fits Hermes

```
            Hermes Agent
   search_backend: searxng   extract_backend: firecrawl
        │ SEARXNG_URL              │ FIRECRAWL_API_URL
        ▼ :8080                    ▼ :3002  (POST /v2/scrape — NATIVE, no adapter)
   ../searxng/            ┌──────── Firecrawl (self-host) ────────┐
   (existing)             │ api ─ playwright-service[patchright] ─ │
                          │ redis ─ rabbitmq ─ postgres           │
                          │ local PDF + Office parsing            │
                          └───────────────┬───────────────────────┘
                                          │ scanned/image PDF only
                                          ▼ :5001
                                  docling-serve-cpu (this dir)
```

## Quick start

Full steps are in [SETUP.md](SETUP.md). The short version:

```bash
# 1. Clone Firecrawl next to this repo and create its .env (see SETUP.md)
# 2. Apply the patchright stealth swap inside the clone:
./apply-patchright.sh /path/to/firecrawl
# 3. Bring up Firecrawl (from its own directory):
#    docker compose up -d
# 4. (optional) Start the Docling sidecar for scanned PDFs:
docker compose -f docker-compose.docling.yml up -d
# 5. Point Hermes at it (see hermes-config.example.yaml + .env.example)
# 6. Verify:
./verify.sh
```

## Files

| File | Purpose |
|---|---|
| [SETUP.md](SETUP.md) | Step-by-step deployment, stealth, proxies, Hermes wiring, escalation |
| [.env.example](.env.example) | Env vars to add to Firecrawl's `.env` + the Hermes-side vars |
| [apply-patchright.sh](apply-patchright.sh) | Best-effort helper to swap `playwright` → `patchright` in a Firecrawl clone |
| [docker-compose.docling.yml](docker-compose.docling.yml) | Standalone Docling CPU sidecar (runnable as-is) |
| [hermes-config.example.yaml](hermes-config.example.yaml) | The `web:` block for Hermes `config.yaml` |
| [verify.sh](verify.sh) | 4-case smoke test against the running backend |

## Important caveats

- **Anti-bot is a bolt-on, not a built-in.** Firecrawl's self-hosted (AGPL) build omits the
  cloud-only "Fire Engine"; out of the box it fails Cloudflare/DataDome. The patchright swap
  + residential proxies are what actually deliver hostile-site capability. patchright alone
  (no proxies) still loses on IP reputation and the hardest WAFs.
- **"Fully OSS" vs paid proxies.** All *software* here is OSS (AGPL/Apache/MIT). But reliably
  defeating hardened WAFs realistically needs **residential proxies** (a paid service) and
  sometimes a CAPTCHA solver. The software stays free; the capability may not.
- **RAM.** Firecrawl's stack wants ~8 GB. 4 GB is the practical floor — cap
  `BROWSER_POOL_SIZE` and concurrency if you must run smaller.
- **AGPL.** Fine for personal/internal self-host. If you ever offer this as a network
  service to third parties, the copyleft obligation triggers — revisit then (the Apache-2.0
  Crawl4AI runner-up avoids this).
- **Local-only posture.** Keep all binds on `127.0.0.1`, matching the SearXNG setup. None of
  these services should be exposed publicly without a reverse proxy + auth.
