#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
root="${HERMES_HOME:-$HOME/.hermes}/plugins"
dest="$root/openai-dot-native"
mkdir -p "$dest"
install -m 644 native/__init__.py native/plugin.yaml dotnative.py dotclient.py dotwake.py "$dest/"
hermes plugins doctor "$dest" --ci
touch "$root"
hermes plugins enable openai-dot-native
