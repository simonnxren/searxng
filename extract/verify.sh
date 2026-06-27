#!/usr/bin/env bash
#
# verify.sh — smoke-test the web_extract adapter across the four MVP cases:
# cooperative page, hostile/Cloudflare page, born-digital PDF, office/scanned doc.
#
# The adapter exposes the Firecrawl wire contract (the same one Hermes' SDK uses):
#   POST {ADAPTER_URL}/v2/scrape  {"url": "...", "formats": ["markdown"]}
# (Internally it's Crawl4AI + Docling, but the contract is what we test.)
#
# Config via env:
#   ADAPTER_URL         default http://127.0.0.1:3002
#   ADAPTER_API_KEY     optional Bearer token (set only if the adapter requires one)
#   COOP_URL            default https://example.com
#   CLOUDFLARE_URL      default https://www.cloudflare.com  (override with a site you KNOW blocks bots)
#   PDF_URL             default https://arxiv.org/pdf/1706.03762  (born-digital)
#   DOC_URL             optional office/scanned doc URL; skipped if unset
set -uo pipefail

ADAPTER_URL="${ADAPTER_URL:-http://127.0.0.1:3002}"
COOP_URL="${COOP_URL:-https://example.com}"
CLOUDFLARE_URL="${CLOUDFLARE_URL:-https://www.cloudflare.com}"
PDF_URL="${PDF_URL:-https://arxiv.org/pdf/1706.03762}"
DOC_URL="${DOC_URL:-}"

AUTH=()
if [[ -n "${ADAPTER_API_KEY:-}" ]]; then
  AUTH=(-H "Authorization: Bearer ${ADAPTER_API_KEY}")
fi

pass=0; fail=0

scrape() { # <label> <url>
  local label="$1" url="$2" body http
  body="$(curl -sS --max-time 90 -w $'\n%{http_code}' "${ADAPTER_URL}/v2/scrape" \
    -H 'Content-Type: application/json' ${AUTH[@]+"${AUTH[@]}"} \
    -d "{\"url\":\"${url}\",\"formats\":[\"markdown\"]}" 2>/dev/null)" || {
      printf '  [FAIL] %-22s connection error to %s\n' "$label" "$ADAPTER_URL"; fail=$((fail+1)); return; }

  http="$(printf '%s' "$body" | tail -n1)"
  body="$(printf '%s' "$body" | sed '$d')"

  local ok len
  read -r ok len < <(printf '%s' "$body" | python3 -c '
import sys, json
try:
    d = json.load(sys.stdin)
except Exception:
    print("0 0"); sys.exit()
data = d.get("data") or {}
md = data.get("markdown") or ""
print(("1" if d.get("success") else "0"), len(md))
' 2>/dev/null || echo "0 0")

  if [[ "$http" == "200" && "$ok" == "1" && "${len:-0}" -gt 0 ]]; then
    printf '  [PASS] %-22s http=%s markdown=%s chars\n' "$label" "$http" "$len"; pass=$((pass+1))
  else
    printf '  [FAIL] %-22s http=%s success=%s markdown=%s chars\n' "$label" "$http" "$ok" "${len:-0}"
    printf '         %s\n' "$(printf '%s' "$body" | head -c 240)"; fail=$((fail+1))
  fi
}

echo "Target: ${ADAPTER_URL}/v2/scrape  (auth: ${ADAPTER_API_KEY:+bearer}${ADAPTER_API_KEY:-none})"
echo
echo "1) Cooperative page"
scrape "cooperative" "$COOP_URL"
echo "2) Cloudflare / hostile page  (needs stealth + proxies to pass)"
scrape "cloudflare" "$CLOUDFLARE_URL"
echo "3) Born-digital PDF  (Crawl4AI local parse)"
scrape "pdf-born-digital" "$PDF_URL"
if [[ -n "$DOC_URL" ]]; then
  echo "4) Office / scanned doc  (Docling sidecar)"
  scrape "doc-docling" "$DOC_URL"
else
  echo "4) Office / scanned doc  (skipped — set DOC_URL to test)"
fi

echo
echo "Summary: ${pass} passed, ${fail} failed."
echo "Note: a Cloudflare FAIL before adding proxies is expected — stealth handles"
echo "fingerprinting, residential proxies handle IP reputation. See ../SPEC.md."
[[ "$fail" -eq 0 ]]
