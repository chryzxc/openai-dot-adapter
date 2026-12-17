#!/bin/bash
# Install the dot2api bridge on this Mac and connect Hermes to it. Safe to run again: it keeps
# existing credentials, leaves a running bridge alone, and only adds what is missing.
#
#   bash scripts/install-bridge.sh
#
# Environment: HERMES_HOME, DOT2API_PORT (8788), DOT2API_LABEL (LaunchAgent label),
# DOT2API_TOKEN_TTL_DAYS (90, lifetime of newly created tokens; dot2api allows up to 365).
set -euo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

[ "$(uname)" = Darwin ] || die "this installer supports macOS only; see docs/setup.md#linux"
for c in git uv curl python3 sqlite3 hermes; do
  command -v "$c" >/dev/null || die "'$c' is required (see docs/setup.md#prerequisites)"
done
ttl_days="${DOT2API_TOKEN_TTL_DAYS:-90}"

echo "1/4 bridge source (dot2api $DOT2API_REF)"
mkdir -p "$DOT_ROOT" "$LOG_DIR"
chmod 700 "$DOT_ROOT"
[ -d "$BRIDGE_DIR/.git" ] || git clone -q "$DOT2API_REPO" "$BRIDGE_DIR"
if ! git -C "$BRIDGE_DIR" cat-file -e "$DOT2API_REF^{commit}" 2>/dev/null; then
  git -C "$BRIDGE_DIR" fetch -q "$DOT2API_REPO" "$DOT2API_REF"
fi
git -C "$BRIDGE_DIR" -c advice.detachedHead=false checkout -q "$DOT2API_REF"
[ "$(git -C "$BRIDGE_DIR" rev-parse HEAD)" = "$DOT2API_REF" ] || die "bridge checkout is not at $DOT2API_REF"
(cd "$BRIDGE_DIR" && uv sync --frozen --no-dev -q)

echo "2/4 bridge storage and credentials"
mkdir -p "$BRIDGE_DATA"
chmod 700 "$BRIDGE_DATA"
[ -f "$BRIDGE_DATA/encryption.key" ] || dot2api init >/dev/null
if [ -s "$SETUP_JSON" ]; then
  echo "    kept existing credentials in $SETUP_JSON"
else
  (umask 077; dot2api setup --ttl $((ttl_days * 86400)) > "$SETUP_JSON.tmp" && mv "$SETUP_JSON.tmp" "$SETUP_JSON")
  echo "    created credentials in $SETUP_JSON (valid $ttl_days days)"
fi

echo "3/4 login service"
if bridge_up; then
  echo "    bridge already answering on $BRIDGE_URL; left as is"
else
  label="$(service_label || true)"
  label="${label:-${DOT2API_LABEL:-com.hermes.openai-dot.bridge}}"
  plist="$HOME/Library/LaunchAgents/$label.plist"
  mkdir -p "$HOME/Library/LaunchAgents"
  python3 -I - "$plist" "$label" "$BRIDGE_DIR" "$BRIDGE_DATA" "$BRIDGE_PORT" "$LOG_DIR/dot2api.log" <<'EOF'
import plistlib, sys
path, label, bridge, data, port, log = sys.argv[1:]
with open(path, 'wb') as f:
    plistlib.dump({
        'Label': label,
        'ProgramArguments': [f'{bridge}/.venv/bin/dot2api', 'serve'],
        'WorkingDirectory': bridge,
        'EnvironmentVariables': {
            'DOT2API_DATA_DIR': data,
            'DOT2API_HOST': '127.0.0.1',          # never listen on the network directly
            'DOT2API_PORT': port,
            'DOT2API_CAPABILITY_URLS': '1',       # ChatGPT's no-auth connector sends the token in the path
            'DOT2API_RATE_PER_MINUTE': '1200',    # Hermes polls each task every 2 s
        },
        'RunAtLoad': True, 'KeepAlive': True,
        'StandardOutPath': log, 'StandardErrorPath': log,
    }, f)
EOF
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  if ! launchctl bootstrap "gui/$(id -u)" "$plist"; then
    die "launchctl refused to load $plist. Hermes blocks launchctl inside its own gateway: run this script once from Terminal.app"
  fi
  for _ in $(seq 1 15); do bridge_up && break; sleep 1; done
  bridge_up || die "bridge did not start; see $LOG_DIR/dot2api.log"
  echo "    started LaunchAgent $label"
fi

echo "4/4 Hermes provider"
hermes plugins enable openai-dot >/dev/null 2>&1 || true
if [ -n "$(hermes_dot_credential_ids)" ]; then
  echo "    Hermes already has an openai-dot credential; kept it"
else
  hermes auth add openai-dot --type api-key --label dot2api-local --api-key "$(setup_value api_key)" >/dev/null
  echo "    registered the bridge key with Hermes"
fi

echo
echo "Bridge installed. Next: bash scripts/expose.sh  (public HTTPS address for ChatGPT)"
