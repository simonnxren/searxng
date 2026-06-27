# Hermes Web-Extract Backend — Crawl4AI adapter (fully OSS)

> Idea-refine one-pager · Date: 2026-06-26
> Provenance: three multi-agent research workflows (89 OSS projects license-verified;
> 5 engine tracks deep-dived + adversarially verified; a dedicated open-core audit).
> **Authoritative design now lives in [`../../SPEC.md`](../../SPEC.md)** — this page is the
> decision narrative.

## Problem Statement

How might we self-host a **genuinely-OSS** `web_extract` backend that returns LLM-ready
Markdown for **all page types** (articles, forums, products, listings) **plus PDFs/office
docs**, survives **JS-heavy and bot-protected** sites, and plugs into **Hermes** with the least
integration friction — using a best-in-class **ready-made engine, not a from-scratch build**?

## Recommended Direction

Deploy **Crawl4AI** (Apache-2.0) as the engine, fronted by a thin **FastAPI adapter** (owned
code) that exposes Firecrawl's `/v2/scrape` contract — so Hermes needs no changes. The adapter
**embeds the Crawl4AI library** (`AsyncWebCrawler`) rather than calling its Docker REST server,
which unlocks Crawl4AI's strongest stealth tier (its REST surface omits it, #1452). Anti-bot =
patchright/UndetectedAdapter + optional residential proxies. Documents = a **Docling** sidecar
(MIT) for office docs + scanned PDFs (born-digital PDFs are parsed by Crawl4AI).

**Why Crawl4AI, not Firecrawl?** Firecrawl initially ranked #1 — *contingent on it being fully
OSS*. A dedicated audit disproved that: Firecrawl is **open-core**. Its self-host code is
AGPL-3.0, but the anti-bot "Fire-engine" layer is **proprietary and withheld** from self-host
(confirmed in Firecrawl's own `SELF_HOST.md` and by a co-founder in issue #468). For a "best
hostile-site **AND** fully-OSS" requirement that fails on both counts simultaneously — the OSS
build is exactly the build that lacks anti-bot. That disqualifies it; Crawl4AI (genuinely
permissive, nothing withheld) becomes the pick.

**Ranking (re-decided after the open-core finding):**

| # | Approach | License | Verdict |
|---|---|---|---|
| **1** | **Crawl4AI + FastAPI `/v2` adapter + patchright + Docling** | Apache-2.0 | Genuinely OSS, nothing withheld; markdown without LLM; full stealth tier when embedded. Costs a thin adapter + office-doc sidecar. |
| ~~D/Q~~ | ~~Firecrawl + patchright + Docling~~ | AGPL (open-core) | **Disqualified** — anti-bot is proprietary/withheld from self-host; fails the fully-OSS + hostile-site bar. |
| 3 | Permissive assembled (Crawlee / Playwright+patchright+curl_cffi) | Apache/MIT/BSD | Maximum openness + first-class OSS anti-bot, but most assembly; no turnkey URL→markdown server. |
| 4 | Lightweight (jina-reader / fastCRW / …) | varies | Easiest drop-in; all fail the hostile-site axis. Clean-page tier only. |

## Key Assumptions to Validate

- [ ] **Crawl4AI's embedded stealth (UndetectedAdapter/patchright) + proxies clears *your*
      target hostile sites** — test against a real Cloudflare/DataDome page. (Crawl4AI default
      config passed ~72% of anti-bot URLs in one benchmark; proxies close the rest.)
- [ ] **The Firecrawl `/v2/scrape` adapter maps cleanly to Crawl4AI** — `fit_markdown` →
      `data.markdown`, `cleaned_html` → `data.html`, title/url/status → `metadata`. Contract test.
- [ ] **Hermes' Firecrawl SDK talks to the adapter keyless** — smoke-test
      `client.scrape(url, formats=['markdown','html'])` against `:3002`.
- [ ] **Docling handles the office/scanned docs you actually hit**, at acceptable CPU latency.

## MVP Scope

**IN:** the FastAPI adapter (`POST /v2/scrape`) embedding Crawl4AI with stealth on; Docling
sidecar; point Hermes (`extract_backend: firecrawl`, `FIRECRAWL_API_URL=127.0.0.1:3002`) and
reuse SearXNG for `/search`. **Verify 4 cases:** cooperative page, Cloudflare page, born-digital
PDF, office/scanned doc.

**OUT (until MVP proves out):** residential proxies (add only if the Cloudflare case fails);
`nodriver`/`zendriver` escalation sidecar; LLM-based `json`/`extract` formats; crawl/map endpoints.

## Not Doing (and Why)

- **Firecrawl** — open-core; its withheld anti-bot is exactly our top requirement. Rejected on principle and on capability.
- **Build the extractor from scratch** — Crawl4AI does fetch/JS/markdown/stealth; we own only the thin adapter.
- **Lightweight servers / jina-reader** — fail the hostile-site axis; clean-page tier only.
- **Chase 100% Cloudflare bypass / a CAPTCHA-solver subscription on day one** — diminishing returns; start with stealth+proxies, escalate only for sites that block.

## Open Questions

- Which **residential-proxy provider/budget**? (The only non-OSS, paid dependency — the
  *software* stays 100% OSS, the *capability* against the hardest WAFs may need paid IPs.)
- How hostile are the real targets, really? If most aren't WAF-hard, skip proxies and stay 100% free.
- 4 GB host now, or provision 8 GB up front?

## Implementation

Design & boundaries: [`../../SPEC.md`](../../SPEC.md). Scaffold & config: [`../../extract/`](../../extract/).
