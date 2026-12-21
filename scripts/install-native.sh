#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
root="$HERMES_HOME/plugins"
dest="$root/openai-dot-native"
mkdir -p "$dest"
install -m 644 native/__init__.py native/plugin.yaml dotnative.py dotagent.py sessions.py dotreview.py DotReview.swift dotclient.py dotwake.py "$dest/"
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

# Hermes auto routing reads per-model metadata, not the provider-wide flag.
vision=providers.openai-dot-native.models.dot-native.supports_vision
if ! current=$(hermes config get "$vision" 2>&1); then
    if [[ "$current" != "Config key not set: $vision" ]]; then
        printf '%s\n' 'Could not check Dot vision capability; leaving configuration untouched.' >&2
        exit 1
    fi
    hermes config set "$vision" true
fi
# A completion may wait for result review, Dot, and the next proposal review.
# Respect explicit provider/model overrides; verification flags unsafe limits.
provider_timeout=providers.openai-dot-native.stale_timeout_seconds
model_timeout=providers.openai-dot-native.models.dot-native.stale_timeout_seconds
for key in "$model_timeout" "$provider_timeout"; do
    if current=$(hermes config get "$key" 2>&1); then
        break
    elif [[ "$current" != "Config key not set: $key" ]]; then
        printf '%s\n' 'Cannot inspect Dot timeout; leaving it unchanged.' >&2
        exit 1
    elif [[ "$key" == "$provider_timeout" ]]; then
        hermes config set "$model_timeout" 600
    fi
done
bash scripts/verify-native.sh
