# Hermes Web-Extract Backend — Self-Hosted Firecrawl + Stealth + Docling

> Idea-refine one-pager · Date: 2026-06-26
> Provenance: two multi-agent research workflows (89 OSS projects license-verified;
> 5 engine tracks deep-dived + adversarially verified; high-effort judge ranking).
> Supersedes an earlier PullMD-based draft (since removed) — PullMD never appeared in,
> nor survived, the verified dataset.

## Problem Statement

How might we self-host a **fully-OSS** `web_extract` backend that returns LLM-ready
Markdown for **all page types** (articles, forums, products, listings) **plus PDFs/office
docs**, survives **JS-heavy and bot-protected** sites, and plugs into **Hermes** with the
least integration friction — using a best-in-class **ready-made engine, not a from-scratch
build**?

## Recommended Direction

Deploy **full self-hosted Firecrawl** (AGPL-3.0 core; fine for personal/internal) as the
engine, and close its one real gap (anti-bot) with two bolt-ons it is architected to
accept:

1. **Swap the render microservice's `playwright` dependency for `patchright`** (Apache-2.0,
   a true Playwright API drop-in — one import change, no API/Hermes changes), ideally with
   `channel=chrome` + xvfb for best evasion.
2. **Feed rotating residential proxies** via Firecrawl's native `PROXY_*` env vars.

Add a **Docling** sidecar (MIT, `docling-serve-cpu`) **only** for scanned/image PDFs;
born-digital PDFs and DOCX/XLSX/PPTX/ODT/RTF are parsed **locally by Firecrawl itself** —
a format-coverage edge no rival engine has.

**Why Firecrawl wins:** it is the *only* candidate that natively serves `POST /v2/scrape`,
giving **literal zero-adapter** Hermes integration (set `FIRECRAWL_API_URL` and done). The
decisive insight from the research: **every** self-hosted OSS engine fails hostile sites
out of the box, so anti-bot is a universal bolt-on, **not** a differentiator — the real
question is *which engine accepts the stealth fix most cleanly and integrates for free*.
Firecrawl's render path is a swappable microservice (`PLAYWRIGHT_MICROSERVICE_URL` →
`apps/playwright-service-ts`); every rival pays the anti-bot tax **and** a custom-shim tax.

**Ranking (for this profile):**

| # | Approach | Score | One-line |
|---|---|---|---|
| **1** | **Firecrawl + patchright + Docling** | **8.5** | Native `/v2/scrape` (zero adapter); only one with built-in office-doc parsing; stealth drops in via 1-import swap. |
| 2 | Crawl4AI + shim + stealth + Docling | 6.0 | Apache-2.0 (no AGPL), but strongest anti-bot is SDK-only (not on Docker REST, #1452); 2nd-best extraction; needs shim + office converter. |
| 3 | Scrapling + shim + Trafilatura | 5.0 | Best raw hostile-fetch, but parser-grade extraction, no PDF/office, not Firecrawl-native. |
| 4 | steel-browser + shim | 4.5 | Clean article extraction, easy deploy — article-centric, no CAPTCHA. |
| 5 | Lightweight (fastCRW/jina-reader/…) | 3.0 | Easiest drop-in; every member fails the hostile-site axis. Clean-page tier only. |

Choose the Apache-2.0 runner-up (**Crawl4AI + shim**) *only* if avoiding AGPL becomes a
hard requirement (e.g. the project later turns commercial / network-served).

## Key Assumptions to Validate

- [ ] **patchright + residential proxies actually clears *your* target hostile sites** —
      test against a real Cloudflare/DataDome page before committing to a proxy budget.
      (patchright alone, no proxies, still fails IP-reputation and the hardest WAFs.)
- [ ] **Host is really ≥8 GB under load** — 4 GB is the OOM-prone floor for
      api+playwright+redis+rabbitmq+postgres. Load-test a crawl; bump RAM or cap
      `BROWSER_POOL_SIZE=1-2` / concurrency `2-3`.
- [ ] **Hermes' Firecrawl SDK talks to the self-host keyless / at wire-parity** —
      smoke-test `client.scrape(url, formats=['markdown','html'])` against `:3002`.
- [ ] **Docling CPU OCR (~13 s/page EasyOCR) latency is acceptable** for scanned PDFs —
      keep OCR auto/optional so born-digital docs stay on Firecrawl's fast local path.

## MVP Scope

**IN:** `docker compose up` Firecrawl (api:3002, playwright-service:3000, redis, rabbitmq,
postgres) with the **patchright swap** baked into `apps/playwright-service-ts`; point Hermes
(`extract_backend: firecrawl`, `FIRECRAWL_API_URL=127.0.0.1:3002`) and reuse the existing
SearXNG for `/search`. **Verify 4 cases:** cooperative page, Cloudflare page, born-digital
PDF, scanned PDF.

**OUT (until the MVP proves out):**
- Residential proxies — add only if the Cloudflare smoke-test fails.
- Docling sidecar — add only when a scanned PDF returns empty.
- `nodriver`/`zendriver` escalation sidecar — for Akamai/DataDome/Turnstile-hard targets.
- LLM-based `json`/`extract` formats (need an `OPENAI_API_KEY` or local Ollama).

## Not Doing (and Why)

- **Build-from-scratch Trafilatura microservice** — explicitly rejected; Firecrawl gives a
  native API + office-doc parsing out of the box that a hand-built service wouldn't.
- **Crawl4AI as the base** — only edge is non-AGPL; costs a shim, an office-doc converter,
  and its best anti-bot tier isn't even exposed on the Docker REST surface you'd deploy (#1452).
- **Lightweight servers / jina-reader** — fail the hostile-site axis; clean-page tier only.
- **Chasing 100% Cloudflare bypass / a CAPTCHA-solver subscription on day one** —
  diminishing returns; start with patchright+proxies, escalate only for sites that block.

## Open Questions

- Which **residential-proxy provider/budget**? (This is the only non-OSS, paid dependency —
  "fully OSS software" and "beat Cloudflare" are in mild tension; the *software* stays
  100% OSS, the *capability* may need paid IPs.)
- How hostile are the real targets, really? If most aren't WAF-hard, skip proxies and stay
  100% free.
- 4 GB host now, or provision 8 GB up front?

## Implementation

Scaffolded under [`extract/`](../../extract/) — see [extract/SETUP.md](../../extract/SETUP.md).
