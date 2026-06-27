# Web Extract Backend (Crawl4AI adapter)

A self-hostable, **genuinely-OSS** `web_extract` backend for Hermes Agent, running alongside
the SearXNG search backend in [`../searxng/`](../searxng/).

- **Engine:** [Crawl4AI](https://github.com/unclecode/crawl4ai) (**Apache-2.0** — genuinely
  permissive, no open-core moat). Does fetch, JS rendering, content→Markdown (Fit Markdown,
  no LLM), and stealth.
- **Adapter (owned code):** a thin FastAPI service that exposes the Firecrawl `/v2/scrape`
  contract and fulfills it by **embedding the Crawl4AI library** (`AsyncWebCrawler`) — not its
  Docker REST server, so we reach Crawl4AI's strongest stealth tier (its REST surface omits
  it, [#1452](https://github.com/unclecode/crawl4ai/issues/1452)).
- **Documents:** [Docling](https://github.com/docling-project/docling) (MIT) sidecar for
  **office docs (DOCX/XLSX/PPTX/ODT/RTF) and scanned PDFs** — the formats Crawl4AI can't parse.
- **Anti-bot:** patchright/UndetectedAdapter (OSS) + optional residential proxies (paid; only
  if a target actually blocks).

> **Status:** design is locked in [`../SPEC.md`](../SPEC.md); the adapter under `adapter/` is
> **not yet implemented**. This directory currently holds the config, Docling sidecar, Hermes
> wiring, and the verify harness.

## Why not Firecrawl?

Firecrawl was the initial pick but was verified to be **open-core**: its self-host code is
AGPL-3.0, but the anti-bot "Fire-engine" layer is **proprietary and withheld** from self-host
(confirmed in its own `SELF_HOST.md` and by a co-founder in issue #468). For a "best
hostile-site **and** fully-OSS" requirement that fails on both counts at once. Crawl4AI is
genuinely permissive with nothing withheld. Full rationale: [`../SPEC.md`](../SPEC.md).

## How it fits Hermes

```
            Hermes Agent
   search_backend: searxng   extract_backend: firecrawl
        │ SEARXNG_URL              │ FIRECRAWL_API_URL
        ▼ :8080                    ▼ :3002  (POST /v2/scrape — Firecrawl shape)
   ../searxng/            ┌──── adapter (FastAPI, owned) ────┐
   (existing)             │  embeds Crawl4AI AsyncWebCrawler  │
                          │  patchright stealth + proxies     │
                          └───────────────┬───────────────────┘
                                          │ office / scanned docs
                                          ▼ :5001
                                  docling-serve-cpu (this dir)
```

The adapter speaks Firecrawl's `/v2/scrape` so Hermes needs **no code changes** — only
`FIRECRAWL_API_URL`. Crawl4AI itself is *not* Firecrawl-compatible; the adapter is the bridge.

## Files

| File | Purpose | Status |
|---|---|---|
| [`../SPEC.md`](../SPEC.md) | Authoritative design, commands, structure, boundaries | ✅ |
| [.env.example](.env.example) | Adapter + Hermes + Docling env | ✅ |
| [docker-compose.docling.yml](docker-compose.docling.yml) | Docling CPU sidecar (runnable) | ✅ |
| [hermes-config.example.yaml](hermes-config.example.yaml) | Hermes `web:` block | ✅ |
| [verify.sh](verify.sh) | 4-case smoke test against the adapter | ✅ |
| `adapter/` | FastAPI service over Crawl4AI | ⏳ to build |

## Caveats

- **Anti-bot is a bolt-on.** Crawl4AI's stealth handles fingerprinting; hardened WAFs also
  need **residential proxies** — a *paid* service. The software stays 100% OSS; the
  capability against the hardest sites may need paid IPs.
- **No office docs in Crawl4AI** — that's what the Docling sidecar covers.
- **Local-only posture.** Keep all binds on `127.0.0.1`, matching SearXNG. No public exposure
  without a reverse proxy + auth.
