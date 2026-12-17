#!/bin/bash
# Copy the openai-dot provider plugin from this repo into Hermes and enable it. Run again after
# pulling changes; a running Hermes gateway picks the new version up for new sessions.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
. "$here/lib.sh"
repo="$(dirname "$here")"
dest="$HERMES_HOME/plugins/openai-dot"

command -v hermes >/dev/null || die "Hermes Agent is not installed (https://hermes-agent.nousresearch.com/docs)"
mkdir -p "$dest"
for f in __init__.py dotclient.py dotwake.py plugin.yaml; do
  install -m 644 "$repo/$f" "$dest/$f"
done
rm -rf "$dest/__pycache__"

# A running gateway re-imports provider plugins when the plugins/ directory's mtime moves (it watches
# for added plugins, not for edits inside one). Touch it so the update is picked up without a restart.
touch "$HERMES_HOME/plugins"

hermes plugins enable openai-dot >/dev/null 2>&1 || true
version="$(sed -n 's/^version: *//p' "$dest/plugin.yaml")"
echo "Installed openai-dot $version into $dest"
echo "New sessions use it; a session already open keeps the version it started with."
