#!/bin/bash
# Publish the bridge's /mcp path on this Mac's Tailscale Funnel address, port 443.
#
# Port 443 on purpose: in testing, the same server on :8443 failed in ChatGPT with "Couldn't reach
# the MCP server" and no request ever arrived, while :443 worked. Only /mcp is published; every other
# path on the host returns 404 from the internet.
set -euo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

bridge_up || die "the bridge is not running on $BRIDGE_URL; run scripts/install-bridge.sh first"
host="$(public_host)" || die "Tailscale is not running or not signed in"

# Never replace something else that already uses port 443 on this machine.
others="$(tailscale_cli serve status --json | python3 -I -c '
import json, sys
d = json.load(sys.stdin)
host = sys.argv[1]
for path, h in (d.get("Web", {}).get(host + ":443", {}).get("Handlers") or {}).items():
    if path != "/mcp":
        print(path, h)
' "$host")"
[ -z "$others" ] || die "port 443 on $host already serves: $others
Move that service to another port first; see docs/troubleshooting.md#port-443-is-already-used"

echo "Turning on Funnel for https://$host/mcp"
echo "If Tailscale prints a link, open it and allow Funnel for this machine; the command then finishes."
tailscale_cli funnel --bg --https=443 --set-path=/mcp "$BRIDGE_URL/mcp"
echo
echo "Done. Next: bash scripts/connector-url.sh --check   (copies the connector address to the clipboard)"
