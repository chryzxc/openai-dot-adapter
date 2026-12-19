# Dot Native — experimental Hermes chat provider

Follow the [first-time setup](../README.md#first-time-setup-dot-native) on the host and profile serving Hermes. From the repository root, run `bash scripts/install-native.sh` to install or upgrade in place. In Herm, refresh the model picker and search for `dot-native` under `openai-dot-native`. For the terminal, run `hermes chat --provider openai-dot-native -m dot-native`.

## Why a plugin can be enabled but missing in Herm

Herm requests `model.options` with `explicit_only=true`. Version 0.1.0 automatically seeded a provider entry. Hermes could list it in the general catalog without counting it as an explicit choice. Starting with 0.2.0, the installer registers `Dot Native (local session)` once using `hermes auth add`. Its value is a public placeholder, not a ChatGPT credential. Never substitute a real secret.

`bash scripts/verify-native.sh` runs two integration checks using the installed Hermes runtime: the profile’s explicit catalog and the live gateway’s picker RPC. It sends no chat messages. If the gateway check skips, rerun it on the host serving that profile when the gateway is ready. A general HTTP model listing doesn’t establish picker visibility. Neither check proves that Dot can answer.

## What reaches ChatGPT

This unofficial client sends the latest user text (up to 8000 bytes) with a reply prefix to the existing personal Dot room on chatgpt.com. It reads the last 20 room messages until a different sender replies with that prefix after the sent message. Both messages stay visible in ChatGPT. The prefix correlates replies; it is not authentication. Use one conversation at a time: **every Hermes chat shares Dot history and memory**. No local tool calls, attachments, system prompt forwarding or independent session history. Some user-message metadata can be sent; avoid sensitive data. The text requests no actions but does not disable Dot's own permissions. Hermes fallbacks can still apply to errors. A cancelled wait does not retract a send.

The existing dotwake helper reads the local Codex/Hermes login and caches room identification in plugin-data/openai-dot. A non-secret marker lets Hermes discover the provider. No tokens are sent to the placeholder base URL. This uses an undocumented messaging interface, not an OpenAI model API. No token or quota reporting. Do not infer that requests are free. A timed-out POST has uncertain delivery; inspect the room before retrying.

Verify with a unique harmless phrase and check both the actual Dot room and the Hermes API-call log for `model=dot-native provider=openai-dot-native`; correct output alone can be a fallback. Unit tests: `python3 -m unittest discover -s tests`.
