#!/usr/bin/env bash
#
# apply-patchright.sh — swap Playwright for patchright in a Firecrawl clone's render
# microservice, so the self-hosted (AGPL) build can handle bot-protected sites.
#
# patchright (https://github.com/Kaliiiiiiiiii-Vinyzu/patchright) is a true drop-in for
# the `playwright` Node API: it removes the Runtime.enable CDP leak, masks
# navigator.webdriver, etc. Firecrawl's render path is an isolated microservice
# (apps/playwright-service-ts), so this swap is transparent to Firecrawl's api AND to
# Hermes — PLAYWRIGHT_MICROSERVICE_URL and the /v2/scrape contract are unchanged.
#
# THIS IS A BEST-EFFORT HELPER. Firecrawl's source layout changes between releases.
# Review the result with `git -C <firecrawl> diff` before building. The manual steps
# are documented in SETUP.md and are the source of truth.
#
# Usage:  ./apply-patchright.sh /path/to/firecrawl
set -euo pipefail

FIRECRAWL_DIR="${1:-}"
if [[ -z "$FIRECRAWL_DIR" ]]; then
  echo "usage: $0 /path/to/firecrawl" >&2
  exit 2
fi

SVC_DIR="$FIRECRAWL_DIR/apps/playwright-service-ts"
if [[ ! -d "$SVC_DIR" ]]; then
  echo "error: $SVC_DIR not found." >&2
  echo "       Pass the root of a Firecrawl clone (the dir containing apps/)." >&2
  echo "       If the render service moved/renamed in your version, apply the swap" >&2
  echo "       manually per SETUP.md." >&2
  exit 1
fi

echo "==> Target render service: $SVC_DIR"

# 1) Add the patchright dependency.
echo "==> Installing patchright (npm)..."
( cd "$SVC_DIR" && npm install patchright )

# 2) Rewrite imports of 'playwright' to 'patchright' in the service source.
#    We only touch the exact module specifier 'playwright' (single/double quoted),
#    leaving 'playwright-core' and type-only imports for manual review.
echo "==> Rewriting imports: 'playwright' -> 'patchright'"
mapfile -t FILES < <(grep -rIl --include='*.ts' --include='*.js' \
  -e "from ['\"]playwright['\"]" -e "require(['\"]playwright['\"])" "$SVC_DIR/src" 2>/dev/null || true)

if [[ ${#FILES[@]} -eq 0 ]]; then
  echo "    (no direct 'playwright' imports found under src/ — check manually; the"
  echo "     service may import from 'playwright-core' or a wrapper.)"
else
  for f in "${FILES[@]}"; do
    cp "$f" "$f.pre-patchright.bak"
    sed -i.tmp -E "s/(from|require\() *(['\"])playwright\2/\1 \2patchright\2/g" "$f"
    rm -f "$f.tmp"
    echo "    patched: ${f#$FIRECRAWL_DIR/}  (backup: $(basename "$f").pre-patchright.bak)"
  done
fi

# 3) Flag playwright-core references for manual attention.
if grep -rIl --include='*.ts' --include='*.js' "playwright-core" "$SVC_DIR/src" >/dev/null 2>&1; then
  echo "==> NOTE: 'playwright-core' references remain (review manually):"
  grep -rIn --include='*.ts' --include='*.js' "playwright-core" "$SVC_DIR/src" | sed 's/^/    /'
fi

cat <<'EOF'

==> Done (best-effort). NEXT, do these MANUALLY (code location varies by version):

  A. In the browser launch options, prefer real Chrome + headed-under-xvfb for the
     strongest evasion:
         chromium.launch({ channel: "chrome", headless: false, ... })
     Headless still works (patchright keeps most stealth); channel=chrome+xvfb is the
     upgrade. If you go headed, install Chrome in the image and run the service under
     xvfb-run (see SETUP.md).

  B. Review the diff before building:
         git -C <firecrawl> diff -- apps/playwright-service-ts

  C. Rebuild & start from the Firecrawl repo root:
         docker compose build playwright-service && docker compose up -d

  D. Validate with ../extract/verify.sh (Cloudflare case especially).

  Remember: patchright handles fingerprinting, NOT IP reputation. For hardened WAFs,
  also set PROXY_SERVER/PROXY_USERNAME/PROXY_PASSWORD (residential) in Firecrawl's .env.
EOF
