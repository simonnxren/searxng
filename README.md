# SearXNG Local Search Backend

This repo runs a local-first [SearXNG](https://docs.searxng.org/) instance for AI agents and local workflows. It is configured to expose a JSON search API on `127.0.0.1:8080` by default, with Valkey available for SearXNG's limiter if you choose to enable it.

The default posture is private and local-only: no public bind, no built-in auth, no TLS, and no API keys.

## Quick Start

```bash
cd searxng
cp -i .env.example .env
cp -i core-config/settings.example.yml core-config/settings.yml
cp -i core-config/limiter.example.toml core-config/limiter.toml
printf 'SEARXNG_SECRET=%s\n' "$(openssl rand -hex 32)" >> .env
docker compose up -d
```

Verify the service:

```bash
curl "http://127.0.0.1:8080/healthz"
curl "http://127.0.0.1:8080/search?q=python&format=json"
```

Open the UI at `http://127.0.0.1:8080`.

## Commands

Run these from the `searxng/` directory.

| Command | Description |
|---|---|
| `docker compose up -d` | Start SearXNG and Valkey |
| `docker compose ps` | Show container status |
| `docker compose logs -f core` | Follow SearXNG logs |
| `docker compose restart core` | Restart SearXNG after config edits |
| `docker compose down` | Stop the stack |
| `docker compose pull && docker compose up -d` | Pull current images and recreate containers |

## Project Layout

```text
.
├── SPEC.md                    # Spec for the web-extract backend
├── docs/
│   ├── AGENT_INTEGRATION.md   # Agent-facing API guide and client snippets
│   ├── SEARXNG_SETUP.md       # Full deployment, config, security, and troubleshooting guide
│   └── ideas/                 # Design one-pagers
├── tasks/                     # Implementation plan + task checklist
├── extract/                   # Web-extract backend (Crawl4AI adapter) for Hermes
│   ├── adapter/               # FastAPI service over Crawl4AI
│   ├── docker-compose.yml
│   └── .env.example
└── searxng/                   # SearXNG search backend
    ├── .env.example
    ├── docker-compose.yml
    └── core-config/
        ├── settings.example.yml
        └── limiter.example.toml
```

Runtime files are intentionally ignored:

- `searxng/.env`
- `searxng/core-config/settings.yml`
- `searxng/core-config/limiter.toml`

Those files can contain local secrets or host-specific settings. Keep reusable defaults in the tracked example files.

## API

Programmatic search uses:

```text
GET http://127.0.0.1:8080/search?q=<query>&format=json
```

Minimum required parameters:

| Parameter | Required | Notes |
|---|---:|---|
| `q` | yes | URL-encoded search query |
| `format=json` | yes | JSON must stay enabled in `core-config/settings.yml` |

Useful optional parameters include `categories`, `engines`, `language`, `time_range`, `safesearch`, and `pageno`.

See [docs/AGENT_INTEGRATION.md](docs/AGENT_INTEGRATION.md) for response shape, client snippets, and agent behavior guidance.

## Security Notes

- The default bind address is `127.0.0.1`; keep it that way for local-only use.
- SearXNG itself is unauthenticated in this setup.
- If you expose it to LAN, Tailscale, or the internet, add firewall rules and a reverse proxy with TLS and authentication.
- Generate a unique `SEARXNG_SECRET` in `searxng/.env`; never commit it.
- Keep `search.formats` limited to the formats you actually need, usually `html` and `json`.

## Documentation

- [SearXNG setup guide](docs/SEARXNG_SETUP.md)
- [AI agent integration guide](docs/AGENT_INTEGRATION.md)
- [Official SearXNG documentation](https://docs.searxng.org/)
