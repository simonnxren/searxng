# Task List — Hermes Web-Extract Backend (Crawl4AI adapter)

> Plan: [plan.md](plan.md) · Spec: [../SPEC.md](../SPEC.md) · Status: **8/9 tasks done — T9 blocked on deploy env**
> Vertical slices — each task is one complete path. Do in order; respect checkpoints.

Legend: `[ ]` todo · `[~]` in progress · `[x]` done · **AC** = acceptance criteria · **V** = verification

---

## Phase 1 — Walking skeleton (F1 happy path, F2, F6)

- [x] **T1. Scaffold + happy-path `/v2/scrape`** — deps: none
  - Build: `extract/adapter/pyproject.toml` (fastapi, uvicorn, crawl4ai [pinned], pydantic v2,
    pydantic-settings, httpx; dev: pytest, ruff, pyright, respx); `app/config.py` (settings);
    `app/schema.py` (Firecrawl request/response models); `app/mapper.py` (minimal url+formats →
    Crawl4AI run config; `result.markdown` → `data.markdown`); `app/crawler.py` (AsyncWebCrawler
    basic); `app/main.py` (`POST /v2/scrape`, `GET /health`).
  - **AC:** `POST /v2/scrape {"url":"https://example.com","formats":["markdown"]}` → `200`
    `{success:true, data:{markdown:<non-empty>, metadata:{sourceURL, statusCode:200}}}`;
    `GET /health` → 200.
  - **V:** `pytest` (mapper unit + `test_contract.py`) green ✅ (7 passed); `ruff` clean ✅.
    ⏳ Live `./verify.sh` case 1 needs crawl4ai + Playwright browsers — run in the deploy env.

- [x] **T2. Firecrawl SDK contract check** — deps: T1
  - **AC:** Firecrawl Python SDK `client.scrape(url, formats=['markdown'])` against
    `http://127.0.0.1:3002` returns markdown **keyless**; response fields match what the SDK
    expects (success/data/markdown/metadata).
  - **V:** wire shape locked by `test_contract.py` ✅; `smoke_sdk.py` added for the live SDK run.
    ⏳ Live run deferred (needs running adapter + `firecrawl-py`).

> ✅ **CHECKPOINT A — contract proven.** T1+T2 green before any further work.

---

## Phase 2 — Options + HTML + JS (F1 full, F3)

- [x] **T3. Full request-option mapping** — deps: T1
  - Build: extend `mapper` for `onlyMainContent` (PruningContentFilter/Fit Markdown),
    `includeTags`/`excludeTags`, `waitFor`, `timeout`; add `html` format (`cleaned_html` →
    `data.html`); enrich `metadata` (title).
  - **AC:** each option produces the corresponding Crawl4AI config; `formats:["markdown","html"]`
    returns both; `metadata.title` populated.
  - **V:** `pytest` mapping cases (one per option) ✅ (`test_run_config.py` + metadata tests, 13 passed).
    Added pure `run_config_kwargs` + `metadata.description/language`; `waitFor`→`delay_before_return_html`.

- [x] **T4. JS / SPA rendering** — deps: T1
  - **AC:** a JS-heavy page (client-rendered) returns non-empty markdown; `waitFor` honored.
  - **V:** code in place (crawler renders via Crawl4AI/Playwright; `waitFor` wired in T3).
    ⏳ Live SPA scrape deferred to `verify.sh` (needs crawl4ai + browsers).

---

## Phase 3 — Stealth / anti-bot (F4)

- [x] **T5. Stealth modes + proxy passthrough** — deps: T1
  - Build: `crawler` honors `STEALTH_MODE` (undetected/patchright/off) and `PROXY_SERVER/
    USERNAME/PASSWORD` (+ per-request `proxy`).
  - **AC:** `STEALTH_MODE=undetected` selects the undetected browser path; proxies forwarded
    when set; cooperative + PDF paths still pass; hostile case best-effort.
  - **V:** pure `browser_plan` unit tests ✅ (`test_stealth.py`, 19 passed total). UndetectedAdapter
    wiring is best-effort (verify against installed crawl4ai at deploy). ⏳ Live Cloudflare
    verification deferred to `verify.sh`.

> ⏸️ **CHECKPOINT B — hostile-site decision (OPEN).** Passthrough *code* is done; *enabling*
> residential proxies is paid/non-OSS → **awaiting user go-ahead** before any provider is used.
> No proxy provider committed.

---

## Phase 4 — Documents (F5)

- [x] **T6. PDF + office/scanned routing via Docling** — deps: T1
  - Build: `app/documents.py` — detect content-type/extension; born-digital PDF → Crawl4AI;
    office (DOCX/XLSX/PPTX/ODT/RTF) + scanned PDF → Docling `POST /v1/convert/source`
    (`to_formats=["md"]`); wrap into `/v2/scrape` shape; empty-PDF → Docling fallback. Wire into
    `main`.
  - **AC:** born-digital PDF → markdown via Crawl4AI; DOCX/scanned → Docling markdown; correct
    routing decision per input.
  - **V:** `pytest test_documents.py` (Docling mocked with `respx`) ✅ (26 passed total).
    ⏳ Live `verify.sh` case 3 (PDF) + case 4 (doc, Docling up); confirm Docling wire schema at deploy.

---

## Phase 5 — Resilience + cache (F7)

- [x] **T7. Optional Valkey cache + error shape** — deps: T1
  - Build: `app/cache.py` (reuse `searxng-valkey`, separate logical DB, `CACHE_ENABLED` gate,
    graceful disable if unavailable); Firecrawl-shaped errors `{success:false, error}`;
    timeouts; no stack-trace leakage.
  - **AC:** cache hit returns identical payload; Valkey-down → service still works (cache off);
    failures return Firecrawl-shaped error with sane status; no internal traces in responses.
  - **V:** `pytest` (cache roundtrip/disabled/error + scraper-exception error shape) ✅ (31 passed).
    Cache fails open (disabled or backend-down → miss, never an error). ⏳ Live cache-hit timing at deploy.

---

## Phase 6 — Packaging & integration (F8, F6 full)

- [x] **T8. Dockerfile + compose** — deps: T1–T7 — *artifacts complete; live up deploy-gated*
  - Build: `extract/adapter/Dockerfile` (python:3.12-slim + Crawl4AI + Playwright browsers +
    patchright) ✅; `extract/docker-compose.yml` (adapter + docling; optional SearXNG network for
    Valkey; `127.0.0.1` binds) ✅; added `redis` dep for the optional cache.
  - **AC:** `docker compose up -d` brings up adapter (:3002) + docling; `/health` 200.
  - **V:** ✅ Built the adapter image (3.19 GB) + ran the full stack; `/health` OK; scrape + PDF→Docling
    (container-to-container) verified live. Added `.dockerignore` to keep the build context lean.

- [~] **T9. End-to-end verify + Hermes wiring** — deps: T8 — *partially verified live*
  - **AC:** `verify.sh` cases green; Hermes performs a real `web_extract`.
  - **V (real run, crawl4ai 0.9.0 + Chromium + docling-serve-cpu):** ✅ `/health`; ✅ live `POST /v2/scrape`
    returns the exact Firecrawl shape (markdown+html+metadata); ✅ `verify.sh` cooperative + cloudflare.com
    PASS; ✅ default `STEALTH_MODE=undetected` works headless; ✅ **PDF path verified** — born-digital `.pdf`
    and extension-less `arxiv.org/pdf/…` both convert via Docling (content-type fallback fix).
    🐛 Fixed: `verify.sh` bash-3.2 array bug + Docling request schema (`sources[kind=http]`).
    ✅ Full `docker compose` stack (built adapter image + docling) verified end-to-end.
    ⏳ Remaining: Hermes app e2e, a real WAF site + proxies.

> ✅ **CHECKPOINT C — ship gate.** All F1–F8 met → commit to `feat/web-extract-backend`.

---

## Notes
- Keep all Crawl4AI calls isolated in `crawler.py`; keep `mapper.py` pure.
- All binds `127.0.0.1`; secrets only in `.env` (gitignored).
- Paid proxies and any non-OSS dep require an explicit ask (SPEC §6).
