#!/usr/bin/env bash
#
# verify.sh — smoke-test the self-hosted Firecrawl web_extract backend across the four
# cases from the MVP plan: cooperative page, Cloudflare page, born-digital PDF, scanned PDF.
#
# Uses only curl + python3. Exercises the SAME wire contract Hermes' Firecrawl SDK uses:
#   POST {FIRECRAWL_URL}/v2/scrape  {"url": "...", "formats": ["markdown"]}
#
# Config via env:
#   FIRECRAWL_URL       default http://127.0.0.1:3002
#   FIRECRAWL_API_KEY   optional Bearer token (set only if you set TEST_API_KEY on Firecrawl)
#   COOP_URL            default https://example.com
#   CLOUDFLARE_URL      default https://www.cloudflare.com  (override with a site you KNOW blocks bots)
#   PDF_URL             default https://arxiv.org/pdf/1706.03762  (born-digital)
#   SCANNED_PDF_URL     optional; skipped if unset
set -uo pipefail

FIRECRAWL_URL="${FIRECRAWL_URL:-http://127.0.0.1:3002}"
COOP_URL="${COOP_URL:-https://example.com}"
CLOUDFLARE_URL="${CLOUDFLARE_URL:-https://www.cloudflare.com}"
PDF_URL="${PDF_URL:-https://arxiv.org/pdf/1706.03762}"
SCANNED_PDF_URL="${SCANNED_PDF_URL:-}"

AUTH=()
if [[ -n "${FIRECRAWL_API_KEY:-}" ]]; then
  AUTH=(-H "Authorization: Bearer ${FIRECRAWL_API_KEY}")
fi

pass=0; fail=0

scrape() { # <label> <url>
  local label="$1" url="$2" body http
  body="$(curl -sS --max-time 90 -w $'\n%{http_code}' "${FIRECRAWL_URL}/v2/scrape" \
    -H 'Content-Type: application/json' "${AUTH[@]}" \
    -d "{\"url\":\"${url}\",\"formats\":[\"markdown\"]}" 2>/dev/null)" || {
      printf '  [FAIL] %-22s connection error to %s\n' "$label" "$FIRECRAWL_URL"; fail=$((fail+1)); return; }

  http="$(printf '%s' "$body" | tail -n1)"
  body="$(printf '%s' "$body" | sed '$d')"

  # Extract markdown length + success via python (no jq dependency).
  local len ok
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

echo "Target: ${FIRECRAWL_URL}/v2/scrape  (auth: ${FIRECRAWL_API_KEY:+bearer}${FIRECRAWL_API_KEY:-none})"
echo
echo "1) Cooperative page"
scrape "cooperative" "$COOP_URL"
echo "2) Cloudflare / hostile page  (needs patchright + proxies to pass)"
scrape "cloudflare" "$CLOUDFLARE_URL"
echo "3) Born-digital PDF  (Firecrawl local parse)"
scrape "pdf-born-digital" "$PDF_URL"
if [[ -n "$SCANNED_PDF_URL" ]]; then
  echo "4) Scanned PDF  (needs Docling sidecar router)"
  scrape "pdf-scanned" "$SCANNED_PDF_URL"
else
  echo "4) Scanned PDF  (skipped — set SCANNED_PDF_URL to test)"
fi

echo
echo "Summary: ${pass} passed, ${fail} failed."
echo "Note: a Cloudflare FAIL before adding proxies is expected — patchright handles"
echo "fingerprinting, residential proxies handle IP reputation. See SETUP.md > Escalation."
[[ "$fail" -eq 0 ]]
