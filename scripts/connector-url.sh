#!/bin/bash
# The ChatGPT connector address contains the dot token: it is copied to the clipboard and only ever
# printed redacted.
#
#   bash scripts/connector-url.sh              copy to the clipboard
#   bash scripts/connector-url.sh --check      copy, then call the address from the public internet
#   bash scripts/connector-url.sh --check-only call it from the public internet; leave the clipboard alone
set -euo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

mode="${1:-}"
url="$(connector_url)"
host="$(public_host)"

if [ "$mode" != "--check-only" ]; then
  printf '%s' "$url" | pbcopy
  [ "$(pbpaste)" = "$url" ] || die "clipboard copy failed"
  echo "Copied to the clipboard: https://$host/mcp/<dot token>"
fi

if [ "$mode" = "--check" ] || [ "$mode" = "--check-only" ]; then
  # This Mac resolves its own name to a tailnet address; ask a public resolver for the Funnel address
  # so the request really goes through the internet, as ChatGPT's would.
  ip="$(dig +short @1.1.1.1 "$host" A | tail -1)"
  [ -n "$ip" ] || die "no public DNS record for $host; is Funnel on? (scripts/expose.sh)"
  out="$(curl -sS -m 20 --resolve "$host:443:$ip" -w '\n%{http_code}' \
    -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
    --data-binary '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' "$url")"
  code="$(printf '%s' "$out" | tail -1)"
  tools="$(printf '%s' "$out" | grep -o '"name": *"[a-z_]*"' | wc -l | tr -d ' ')"
  [ "$code" = 200 ] && [ "$tools" -ge 1 ] || die "public tools/list returned HTTP $code with $tools tools"
  echo "Public check: HTTP 200, $tools tools (via $ip)"
fi
