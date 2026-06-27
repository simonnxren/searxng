# Implementation Plan — Hermes Web-Extract Backend (Crawl4AI adapter)

> Plan-mode artifact · 2026-06-26 · Source of truth: [../SPEC.md](../SPEC.md)
> Status: **awaiting human review — no code written yet**
> Task checklist: [todo.md](todo.md)

## Objective (recap)

Build a thin **FastAPI adapter** that exposes Firecrawl's `POST /v2/scrape` contract and
fulfills it by **embedding the Crawl4AI library** (`AsyncWebCrawler`), with a **Docling**
sidecar for office/scanned docs. Hermes talks to it via `extract_backend: firecrawl` +
`FIRECRAWL_API_URL` with **no Hermes changes**. All deps genuinely OSS. Acceptance = SPEC
F1–F8.

## Component dependency graph

```
        config.py ──────────────┐ (settings: stealth, proxy, docling url, cache, port)
            │                    │
        schema.py ──► mapper.py  │  (pure Firecrawl<->Crawl4AI translation)
            │            │       │
            │            ▼       ▼
            │        crawler.py (AsyncWebCrawler: render, stealth, proxy)
            │            │
            │        documents.py (PDF detect; office/scanned -> Docling via httpx)
            │            │
            │        cache.py (optional Valkey; reuse searxng-valkey)
            │            │
            └────────► main.py (FastAPI: POST /v2/scrape, GET /health) ◄── wires all
                          │
                  packaging: pyproject.toml -> Dockerfile -> extract/docker-compose.yml
                          │
                  verify.sh (exists) + Hermes wiring (config.yaml) ── end-to-end
```

**Ordering forced by the graph:** `config` + `schema` are foundational; `mapper` is pure and
testable first; `crawler` needs config+mapper; `documents`/`cache` are independent add-ons that
plug into `main`; packaging and Hermes wiring come last. But tasks below are **sliced
vertically** — each delivers one complete request→response path, touching whatever components
that path needs, rather than finishing one component at a time.

## Phased vertical slices

Each phase is a working increment; later phases extend the same live path.

### Phase 1 — Walking skeleton: cooperative URL → Firecrawl-shaped markdown
**Delivers:** F1 (happy path), F2, F6 (contract). The whole integration risk lives here, so
it goes first. Minimal `config` + `schema` + `mapper` + `crawler` + `main`, just enough to
scrape `example.com` and return `{success, data:{markdown, metadata}}`.
**Why first:** proves the Firecrawl wire contract end-to-end before any feature breadth.

> **CHECKPOINT A — contract proven.** Firecrawl Python SDK `client.scrape()` against `:3002`
> returns markdown; `verify.sh` case 1 green. Do not proceed until green — it de-risks
> everything downstream.

### Phase 2 — Full option mapping + HTML format + JS rendering
**Delivers:** F1 (full options), F3. Extend `mapper` for `onlyMainContent` (Fit Markdown /
PruningContentFilter), `includeTags`/`excludeTags`, `waitFor`, `timeout`, and the `html`
format (`cleaned_html` → `data.html`); confirm JS/SPA pages render.

### Phase 3 — Stealth / anti-bot
**Delivers:** F4. `crawler` stealth via `STEALTH_MODE` (undetected/patchright) + `PROXY_*`
passthrough. Cooperative + PDF paths must still pass; hostile is best-effort.

> **CHECKPOINT B — hostile-site decision.** Run `verify.sh` (and a real target list). If
> stealth alone is insufficient, **residential proxies are a paid, non-OSS dependency → STOP
> and ask** (SPEC boundary). Decide proxies in/out before continuing.

### Phase 4 — Documents: PDF + office/scanned via Docling
**Delivers:** F5. `documents.py`: detect content-type/extension; born-digital PDF → Crawl4AI;
office (DOCX/XLSX/PPTX/ODT/RTF) + scanned PDF → Docling `POST /v1/convert/source`
(`to_formats=["md"]`), wrapped into the `/v2/scrape` shape; empty-PDF → Docling fallback.

### Phase 5 — Resilience + optional cache + error shape
**Delivers:** F7 + hardening. `cache.py` optional Valkey (reuse `searxng-valkey`, separate DB,
`CACHE_ENABLED` gate, graceful disable). Firecrawl-shaped error responses; timeouts; no stack
traces leaked.

### Phase 6 — Packaging & end-to-end integration
**Delivers:** F8, F6 (full). `Dockerfile` (python:3.12-slim + Crawl4AI + Playwright browsers +
patchright), `extract/docker-compose.yml` (adapter + docling, join the SearXNG network for
Valkey, `127.0.0.1` binds), finalize `.env.example`/`README`. Full `verify.sh` green; Hermes
end-to-end extract.

> **CHECKPOINT C — ship gate.** All F1–F8 met; `ruff`+`pyright`+`pytest` clean; `verify.sh`
> 4-case green (hostile per Checkpoint B); Hermes `web_extract` works end-to-end. Then commit.

## Risks & mitigations

| Risk | Mitigation |
|---|---|
| Crawl4AI config/result API differs from assumptions | Pin a Crawl4AI version in `pyproject`; read its docs during Phase 1; isolate all Crawl4AI calls in `crawler.py`. |
| Firecrawl `/v2` response fields Hermes' SDK expects | Verify against the Firecrawl Python SDK during Phase 1 contract test (Checkpoint A). |
| Playwright/undetected in Docker (headless vs xvfb) | Start headless; add real Chrome + xvfb only if hostile pass-rate demands (Checkpoint B). |
| Docling `/v1/convert/source` request schema | Confirm against docling-serve during Phase 4; mock with `respx` in unit tests. |
| `onlyMainContent` semantics mismatch | Cover with `mapper` unit tests; compare against Firecrawl behavior. |
| Hostile sites need paid proxies (tension with "fully OSS") | Explicit human gate at Checkpoint B; software stays OSS regardless. |

## Definition of done (per SPEC §5)

A change is done when: unit + contract tests green, `ruff`/`pyright` clean, and the relevant
`verify.sh` case passes locally. v1 is done at Checkpoint C.

## Out of scope (v1)

`nodriver`/`zendriver` escalation sidecar; LLM `json`/`extract` formats; crawl/map endpoints;
managed UI. (SPEC §1.)
