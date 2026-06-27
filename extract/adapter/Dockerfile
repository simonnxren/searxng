# Web-extract adapter: FastAPI + Crawl4AI (embedded) + patchright stealth.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Minimal base tools; Playwright's own installer pulls the rest of the browser libs.
RUN apt-get update && apt-get install -y --no-install-recommends \
        wget ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY app ./app

# Install the adapter + engine. crawl4ai pulls Playwright; patchright adds the stealth driver.
# crawl4ai-setup and patchright install fetch the Chromium binaries used at runtime.
RUN pip install . patchright \
    && playwright install-deps chromium \
    && crawl4ai-setup \
    && patchright install chromium

EXPOSE 3002

# Bind 0.0.0.0 inside the container; the host publish is restricted to 127.0.0.1 in compose.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "3002"]
