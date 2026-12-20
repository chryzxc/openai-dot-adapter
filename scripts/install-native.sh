#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
root="$HERMES_HOME/plugins"
dest="$root/openai-dot-native"
mkdir -p "$dest"
install -m 644 native/__init__.py native/plugin.yaml dotnative.py dotagent.py DotReview.swift dotclient.py dotwake.py "$dest/"
hermes plugins doctor "$dest" --ci
touch "$root"
hermes plugins enable openai-dot-native

# Herm requests explicit providers. A plugin-seeded row is not an opt-in.
# This public marker grants no access. Never pass a ChatGPT credential here.
label='Dot Native (local session)'
entries=$(hermes auth list openai-dot-native)
if ! grep -Fq "${label} api_key" <<< "$entries"; then
    hermes auth add openai-dot-native --type api-key --label "$label" --api-key local-session-marker
fi

bash scripts/verify-native.sh
