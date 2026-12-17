#!/bin/bash
# Undo scripts/install-bridge.sh and scripts/expose.sh.
#
#   bash scripts/uninstall.sh           stop publishing, stop the service, remove the Hermes credential
#   bash scripts/uninstall.sh --purge   also delete the bridge, its database and tokens (irreversible)
#
# The Hermes plugin itself is removed separately: hermes plugins remove openai-dot
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

tailscale_cli funnel --https=443 --set-path=/mcp off 2>/dev/null && echo "Funnel: /mcp no longer published"

if label="$(service_label)"; then
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null
  rm -f "$HOME/Library/LaunchAgents/$label.plist"
  echo "LaunchAgent $label removed"
fi

for id in $(hermes_dot_credential_ids); do hermes auth remove openai-dot "$id" >/dev/null && echo "Hermes credential $id removed"; done

if [ "${1:-}" = "--purge" ]; then
  rm -rf "$DOT_ROOT" && echo "Deleted $DOT_ROOT"
fi
echo "Also delete the connector in ChatGPT (Plugins > Manage) so dot stops trying to reach it."
