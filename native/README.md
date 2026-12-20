# Dot Native — experimental Hermes chat provider

Follow the [first-time setup](../README.md#first-time-setup-dot-native) on the host and profile serving Hermes. From the repository root, run `bash scripts/install-native.sh` to install or upgrade in place. In Herm, refresh the model picker and search for `dot-native` under `openai-dot-native`. For the terminal, run `hermes chat --provider openai-dot-native -m dot-native`.

## Why a plugin can be enabled but missing in Herm

Herm requests `model.options` with `explicit_only=true`. Version 0.1.0 automatically seeded a provider entry. Hermes could list it in the general catalog without counting it as an explicit choice. Starting with 0.2.0, the installer registers `Dot Native (local session)` once using `hermes auth add`. Its value is a public placeholder, not a ChatGPT credential. Never substitute a real secret.

`bash scripts/verify-native.sh` runs two integration checks using the installed Hermes runtime: the profile’s explicit catalog and the live gateway’s picker RPC. It sends no chat messages. If the gateway check skips, rerun it on the host serving that profile when the gateway is ready. A general HTTP model listing doesn’t establish picker visibility. Neither check proves that Dot can answer.

## What reaches ChatGPT

The adapter sends the current user turn or a reviewed function result to the existing personal Dot room. It does not replay the system prompt or full client transcript. Dot sees prior messages in the room, not an isolated client session. User text may include metadata. The client checks the last 20 messages for a different sender replying with a fresh prefix after the sent message. This correlates replies but does not authenticate the sender. Use one chat at a time. Cancellation does not retract a message. Dot retains its own permissions and Hermes may apply configured fallbacks.

## Reviewed function calls

Version 0.3.0 adds a text protocol for OpenAI-style functions. The adapter sends function and argument names (required names only if space is tight), not full schemas. Dot proposes one call or answers. The adapter checks the name against the current request and checks required and declared argument keys. The host must still validate argument types and enforce permissions. No connector is required. The adapter never executes a proposed command itself.

On the Mac running the provider, install Apple Command Line Tools if `swift --version` is unavailable. An interactive desktop is required. Review the exact proposed arguments before choosing **Allow once**. The client can then run the tool subject to its normal permissions. A separate prompt asks whether to share its result with the persistent room. Reject secrets and unexpected actions. A missing review UI, denial, unmatched result ID, malformed proposal or oversized request stops the adapter. Do not configure automatic retries or fallback for sensitive work. A headless gateway cannot approve requests.

To test, offer a harmless read-only function and request a small result. A compatible client sends back the assistant message with its `tool_calls`, then a `role: tool` message with the matching `tool_call_id` and string content. Keep results small: each turn including protocol overhead must fit 8,000 UTF-8 bytes. There is no parallel call support. Set `tool_choice: none` for text only.

For a screenshot, attach a clear PNG or JPEG with readable text. macOS Vision extracts text locally from inline image data or a hash-verified Hermes native input. Review the extracted text before sending. Up to four images of 8 MB each are accepted. Dot does not receive pixels, so colors, layouts and small text can be missed. Remote URLs and arbitrary file paths are not supported.

The existing dotwake helper reads the local Codex/Hermes login and caches room identification in plugin-data/openai-dot. A non-secret marker lets Hermes discover the provider. No tokens are sent to the placeholder base URL. This uses an undocumented messaging interface, not an OpenAI model API. No token or quota reporting. Do not infer that requests are free. A timed-out POST has uncertain delivery; inspect the room before retrying.

Verify with a unique harmless phrase and check both the actual Dot room and the Hermes API-call log for `model=dot-native provider=openai-dot-native`; correct output alone can be a fallback. Unit tests: `python3 -m unittest discover -s tests`.
