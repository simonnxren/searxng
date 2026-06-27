# SPEC — Hermes Web-Extract Backend (Crawl4AI adapter)

> Spec-driven-development artifact · 2026-06-26 · Status: **Approved — v1 code complete**
> (adapter implemented + unit-tested; live deploy/verify pending — see tasks/todo.md)
> Idea source: [docs/ideas/hermes-web-extract-backend.md](docs/ideas/hermes-web-extract-backend.md)
> Engine decision: **Crawl4AI (Apache-2.0)** — chosen over Firecrawl after verifying
> Firecrawl is **open-core** (its anti-bot "Fire-engine" is proprietary and withheld from
> self-host). See [Background](#background--why-not-firecrawl).

---

## 1. Objective

Build a **self-hostable, genuinely-OSS `web_extract` backend** that returns LLM-ready
Markdown and integrates with **Hermes Agent** via its Firecrawl extract backend
(`extract_backend: firecrawl` → `FIRECRAWL_API_URL` → `POST /v2/scrape`), running alongside
the existing SearXNG search backend in [searxng/](searxng/).

**The thing we own and build** is a thin **adapter service**: a FastAPI app that exposes the
Firecrawl `/v2/scrape` contract and fulfills it by **embedding the Crawl4AI library directly**
(`AsyncWebCrawler`), with a Docling sidecar for documents Crawl4AI can't parse. The heavy
lifting (fetch, JS render, content→markdown, stealth) is Crawl4AI's; we own the API surface,
the request/response mapping, document routing, and configuration.

### Target users
- **Primary:** the repo owner — personal/internal AI agents and local workflows.
- **Consumer:** Hermes Agent (and any Firecrawl-SDK client) on the same trusted host.

### Success criteria
1. Hermes performs `web_extract` against this backend with **no Hermes code changes** — only
   `FIRECRAWL_API_URL` set. The Firecrawl Python SDK's `client.scrape(url, formats=[...])`
   works at the wire level (keyless).
2. Returns clean Markdown for **articles, forums, products, listings, and docs**.
3. Parses **PDFs and office docs** (born-digital locally; scanned/office via Docling).
4. **Best-effort hostile-site capability**: strongest Crawl4AI stealth tier reachable
   (UndetectedAdapter/patchright) + optional proxies — *not* limited by the Crawl4AI Docker
   REST parity gap (#1452), because we embed the library.
5. **Every dependency is genuinely OSS** (Apache/MIT/BSD/MPL/AGPL). No open-core core
   component; no proprietary/cloud-only feature in the critical path.

### Core features & acceptance criteria

| ID | Feature | Acceptance |
|---|---|---|
| F1 | `POST /v2/scrape` Firecrawl-shaped | Accepts `{url, formats:["markdown","html"], onlyMainContent, includeTags, excludeTags, waitFor, timeout, proxy}`; returns `{success, data:{markdown, html?, metadata:{title, sourceURL, statusCode}}}`. Contract test passes. |
| F2 | Markdown extraction, no LLM | Crawl4AI Fit Markdown (heuristic/BM25 pruning); no LLM/API key required for default scrape. |
| F3 | JS rendering | JS-heavy/SPA pages render via Crawl4AI Playwright and yield non-empty markdown. |
| F4 | Stealth / anti-bot | UndetectedAdapter/patchright enabled; optional `PROXY_*` honored and forwarded. Hostile case in `verify.sh` passes once proxies are configured. |
| F5 | Documents | Born-digital PDF → Crawl4AI; scanned PDF + office (DOCX/XLSX/PPTX/ODT/RTF) → Docling sidecar, wrapped into the `/v2/scrape` response shape. |
| F6 | Hermes integration | Keyless; works with `extract_backend: firecrawl`. Smoke-tested with the Firecrawl SDK. |
| F7 | Cache (optional) | Response cache via the existing Valkey; disabled cleanly if unavailable. |
| F8 | Verify | `verify.sh` 4-case smoke: cooperative + born-digital PDF + office-doc **must pass** in v1; hostile passes after proxies. |

**Out of v1 scope:** `nodriver`/`zendriver` escalation sidecar; LLM-based `json`/`extract`
formats; crawl/map endpoints (scrape only); a managed UI.

---

## 2. Commands

Run from the service directory ([extract/](extract/)) unless noted.

| Command | Purpose |
|---|---|
| `docker compose up -d` | Start the adapter (+ Docling sidecar). Reuses SearXNG's Valkey. |
| `docker compose logs -f adapter` | Follow adapter logs. |
| `docker compose build adapter` | Rebuild after code/dep changes. |
| `docker compose -f docker-compose.docling.yml up -d` | Start Docling alone (dev). |
| `uv sync` (or `pip install -e ".[dev]"`) | Install adapter deps for local dev. |
| `uvicorn app.main:app --reload --port 3002` | Run adapter locally (no Docker). |
| `pytest` | Unit + contract tests. |
| `ruff check . && ruff format --check .` | Lint + format gate. |
| `pyright` (or `mypy app`) | Type check. |
| `./verify.sh` | 4-case live smoke test against `:3002`. |

---

## 3. Project structure

```
.
├── SPEC.md                         # this file
├── docs/ideas/hermes-web-extract-backend.md
├── searxng/                        # existing search backend (unchanged)
└── extract/                        # the web_extract backend
    ├── adapter/                    # OWNED CODE — FastAPI service over Crawl4AI
    │   ├── app/
    │   │   ├── main.py             # FastAPI app, POST /v2/scrape, /health
    │   │   ├── schema.py           # pydantic models: Firecrawl request/response
    │   │   ├── crawler.py          # Crawl4AI AsyncWebCrawler wrapper (stealth/proxy config)
    │   │   ├── mapper.py           # pure fns: Firecrawl <-> Crawl4AI translation
    │   │   ├── documents.py        # PDF/office detection + Docling routing
    │   │   ├── cache.py            # optional Valkey cache
    │   │   └── config.py           # env-driven settings (pydantic-settings)
    │   ├── tests/
    │   │   ├── test_mapper.py      # pure mapping unit tests
    │   │   ├── test_contract.py    # /v2/scrape request/response contract
    │   │   └── test_documents.py   # routing logic (Docling mocked)
    │   ├── Dockerfile
    │   └── pyproject.toml
    ├── docker-compose.yml          # adapter + docling; external Valkey from searxng
    ├── docker-compose.docling.yml  # standalone Docling sidecar (kept from prior scaffold)
    ├── .env.example                # adapter + Hermes + Docling env
    ├── hermes-config.example.yaml  # Hermes web: block (kept)
    ├── verify.sh                   # 4-case smoke (targets the adapter)
    └── README.md                   # overview → points here for the full design
```

> Reconciliation done: the original Firecrawl scaffold has been realigned to Crawl4AI.
> Removed `apply-patchright.sh` (a Firecrawl-source patcher) and the old `SETUP.md` (its
> content is folded into this SPEC + `README.md`). Kept `docker-compose.docling.yml` and
> `hermes-config.example.yaml`. Rewrote `README.md`, `.env.example`, and `verify.sh`. Still
> to add: `adapter/` (the owned FastAPI service) and `extract/docker-compose.yml`.

---

## 4. Code style

- **Language:** Python 3.12, fully async (FastAPI + `AsyncWebCrawler`).
- **Models:** pydantic v2 for request/response + `pydantic-settings` for config (env-driven).
- **Formatting/lint:** `ruff` (lint + format), line length 100. No `black`/`flake8` separately.
- **Types:** type hints everywhere; `pyright` (or `mypy`) clean. No bare `Any` in public fns.
- **HTTP:** `httpx.AsyncClient` for Docling calls; no `requests`.
- **Purity:** keep `mapper.py` translation as pure functions (easy to unit-test, no I/O).
- **Errors:** never leak stack traces in responses; return Firecrawl-shaped
  `{"success": false, "error": "..."}` with appropriate status codes.
- **Config over code:** stealth mode, proxies, Docling URL, cache all via env; sane defaults.
- **Comments:** match the repo's existing density (purposeful, explain *why*).

---

## 5. Testing strategy

- **Unit (fast, no network):** `mapper.py` Firecrawl↔Crawl4AI translation; document-type
  detection; config parsing. Docling calls mocked with `respx`/`httpx` mock.
- **Contract:** `POST /v2/scrape` request/response matches the Firecrawl shape Hermes' SDK
  expects (this is the integration guarantee — test it explicitly).
- **Integration (live, opt-in):** `verify.sh` runs the 4 cases against a running stack:
  1. cooperative page (`example.com`) — must pass
  2. hostile/Cloudflare page — expected to pass **after** proxies; documented otherwise
  3. born-digital PDF (`arxiv.org/pdf/...`) — must pass
  4. scanned PDF / office doc → Docling — must pass once sidecar is up
- **CI (optional):** `ruff` + `pyright` + `pytest` on push. Live integration stays manual
  (needs Docker + browsers + possibly proxies).
- **Definition of done for a change:** unit + contract green, lint/type clean, and the
  relevant `verify.sh` case passes locally.

---

## 6. Boundaries

**Always**
- Keep all binds on `127.0.0.1` (match the SearXNG local-first posture).
- Use only **genuinely OSS** dependencies (Apache/MIT/BSD/MPL/AGPL); record each dep's
  license. Prefer permissive.
- Preserve the Firecrawl `/v2/scrape` wire contract so Hermes needs no changes.
- Keep secrets/proxy creds in `.env` (gitignored); ship `.env.example` only.
- Verify a license claim against primary sources before calling anything "open source".

**Ask first**
- Adding any **paid or non-OSS** dependency (residential proxy provider, CAPTCHA solver, a
  hosted API) — these are escalation, not defaults.
- Exposing the service beyond `127.0.0.1`, or adding auth/reverse-proxy.
- Introducing an **LLM dependency** (for `json`/`extract` formats) or a GPU requirement.
- Changing the public API shape or adding endpoints beyond `/v2/scrape` + `/health`.

**Never**
- Depend on **open-core or proprietary** components in the critical path (the reason we left
  Firecrawl) — e.g. cloud-only "Fire-engine"-style features.
- Commit secrets, proxy credentials, or `.env`.
- Claim "fully open source" without verifying the license **and** checking for withheld
  features.
- Use a tool's hosted cloud API as a hidden fallback (it must run self-hosted/offline for
  the core path).

---

## Background — why not Firecrawl

Firecrawl was the initial pick but verification (primary sources: its `SELF_HOST.md`,
`apps/api` source, co-founder statement in issue #468) confirmed it is **open-core**: the
self-hostable code is AGPL-3.0 (real OSS), but the anti-bot/proxy/stealth layer
("Fire-engine") is **proprietary and withheld from self-host**. For a requirement of *best
hostile-site capability AND fully open source*, that fails on both counts at once — the OSS
build is exactly the build that lacks anti-bot. Crawl4AI (Apache-2.0) is genuinely permissive
with no withheld core, returns markdown without an LLM, and its stealth tier is fully usable
when the library is embedded directly (bypassing the Docker-REST parity gap, #1452). The
trade-off accepted: a thin Firecrawl `/v2/scrape` adapter (owned code) and a Docling sidecar
for office docs — both small, and both fully OSS.
