# Shared paths and helpers for the openai-dot scripts. Sourced, not run.
# Every path can be moved with HERMES_HOME; nothing here prints a secret.

HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
DOT_ROOT="$HERMES_HOME/plugin-data/openai-dot"   # everything this project stores
BRIDGE_DIR="$DOT_ROOT/dot2api"                   # the bridge source and its .venv
BRIDGE_DATA="$DOT_ROOT/data"                     # bridge database and encryption key
BRIDGE_DB="$BRIDGE_DATA/dot2api.sqlite3"
SETUP_JSON="$DOT_ROOT/setup.json"                # api_key, dot_token, queue (mode 600)
BRIDGE_PORT="${DOT2API_PORT:-8788}"
BRIDGE_URL="http://127.0.0.1:$BRIDGE_PORT"
LOG_DIR="$HERMES_HOME/logs/openai-dot"

# The bridge is third-party code; install exactly this reviewed commit.
DOT2API_REPO="https://github.com/Pluviobyte/dot2api.git"
DOT2API_REF="66a761505ff73c5dca730260efcaeb5697db81ad"

die() { echo "error: $*" >&2; exit 1; }

tailscale_cli() {
  if command -v tailscale >/dev/null 2>&1; then tailscale "$@"
  elif [ -x /Applications/Tailscale.app/Contents/MacOS/Tailscale ]; then /Applications/Tailscale.app/Contents/MacOS/Tailscale "$@"
  else die "Tailscale CLI not found (install Tailscale and sign in; see docs/setup.md)"; fi
}

# Read one field of setup.json without echoing the file.
setup_value() {
  [ -s "$SETUP_JSON" ] || die "$SETUP_JSON is missing; run scripts/install-bridge.sh first"
  python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$SETUP_JSON" "$1"
}

public_host() {
  tailscale_cli status --json | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'
}

# The secret connector address ChatGPT uses. Never print it; pipe it.
connector_url() { echo "https://$(public_host)/mcp/$(setup_value dot_token)"; }

bridge_up() { curl -sf -m 3 "$BRIDGE_URL/healthz" >/dev/null 2>&1; }

# Entry ids of the openai-dot credentials Hermes holds (from `hermes auth list`, which never shows keys).
hermes_dot_credential_ids() {
  hermes auth list 2>/dev/null | awk '/^openai-dot[ (]/{p=1; next} /^[^ ]/{p=0} p' \
    | grep -o 'id=[A-Za-z0-9]*' | cut -d= -f2
}

dot2api() { DOT2API_DATA_DIR="$BRIDGE_DATA" "$BRIDGE_DIR/.venv/bin/dot2api" "$@"; }

# Label of the LaunchAgent that runs this bridge, whatever it was named at install time.
service_label() {
  local f
  for f in "$HOME"/Library/LaunchAgents/*.plist; do
    [ -f "$f" ] || continue
    if grep -q "$BRIDGE_DIR/.venv/bin/dot2api" "$f" 2>/dev/null; then basename "$f" .plist; return 0; fi
  done
  return 1
}
