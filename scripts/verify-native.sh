#!/bin/bash
# Check the configured profile and Herm's live picker RPC without sending a chat.
set -euo pipefail
cd "$(dirname "$0")/.."
export HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
hermes --run-module unittest discover -v -s checks -p native_picker.py