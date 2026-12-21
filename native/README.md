# Dot Native — experimental Hermes chat provider

Follow the [first-time setup](../README.md#first-time-setup-dot-native) on the host and profile serving Hermes. From the repository root, run `bash scripts/install-native.sh` to install or upgrade in place. In a gateway client, refresh the model picker and search for `dot-native` under `openai-dot-native`. For the terminal, run `hermes chat --provider openai-dot-native -m dot-native`.

## Automatic image sharing

By default Dot previews each image. To send inline attachments and their accompanying text directly to the persistent shared Dot room without either prompt, enable this for the current Hermes profile (0.4.4+):

```sh
dir="${HERMES_HOME:-$HOME/.hermes}/plugin-data/openai-dot-native"
mkdir -p "$dir" && touch "$dir/auto-images"
```

Remove the `auto-images` file to restore previews. The provider checks it on each request. Path-only images normally require review. With both `auto-images` and `auto-tools` enabled, Dot never opens a review window. References without matching inline pixels stop with an inline error instead of uploading a local file. Both flags live outside the plugin and survive reinstalls. Tool review is configured separately. The standalone adapter ignores this setting.

## Why a plugin can be enabled but missing from the model picker

Some clients request `model.options` with `explicit_only=true`. Version 0.1.0 automatically seeded a provider entry. Hermes could list it in the general catalog without counting it as an explicit choice. Starting with 0.2.0, the installer registers `Dot Native (local session)` once using `hermes auth add`. Its value is a public placeholder, not a ChatGPT credential. Never substitute a real secret.

`bash scripts/verify-native.sh` checks the profile’s explicit catalog, the desktop image route through the installed provider up to local review, and the live gateway’s picker RPC. The installer sets `providers.openai-dot-native.models.dot-native.supports_vision` to `true` if unset. This tells Hermes in auto mode to pass image bytes, not just a path. Explicit text routing, a global vision override or an auxiliary vision backend may take precedence. Verification fails on a text-only route instead of treating a recognized path as proof of native vision. It sends no chat messages. If the gateway check skips, rerun it on the host serving that profile when the gateway is ready. A general HTTP model listing doesn’t establish picker visibility. Neither check proves that Dot can answer.

## What reaches ChatGPT

The adapter sends the current user turn or a matching function result to the existing personal Dot room. It does not replay the system prompt or full client transcript. Dot sees prior messages in the room, not an isolated client session. User text may include metadata. The client checks the last 20 messages for a different sender replying with a fresh prefix after the sent message. This correlates replies but does not authenticate the sender. Use one chat at a time. Cancellation does not retract a message. Dot retains its own permissions and Hermes may apply configured fallbacks.

## Reviewed function calls

The adapter uses a text protocol for OpenAI-style functions. The adapter sends function and argument names (required names only if space is tight), not full schemas. Dot proposes one call or answers. The adapter checks the name against the current request and checks required and declared argument keys, simple property types and enums. The host must still validate argument types and enforce permissions. No connector is required. The adapter never executes a proposed command itself.

**Hermes only:** An `auto-tools` file in the profile’s `plugin-data/openai-dot-native/` directory turns off both Dot dialogs for tool proposals and matching results. Hermes still enforces tool permissions. Tool output, including file contents, goes directly to the persistent shared Dot room. Use only with trusted, non-sensitive tasks. Remove the file to restore review. This setting does not affect image sharing or the standalone adapter.

The provider works from the Hermes Agent CLI. On Linux, run the provider in a foreground terminal and type the displayed code to approve once. Press Enter to deny. On macOS, install Apple Command Line Tools for Swift and choose **Allow once** on the desktop. Review the exact proposed arguments first. The client can then run the tool subject to its normal permissions. A separate prompt asks whether to share its result with the persistent room. Reject secrets and unexpected actions. A missing review UI, denial, unmatched result ID, malformed proposal or oversized request stops the adapter. Do not configure automatic retries or fallback for sensitive work. A headless gateway cannot approve requests.

To test, offer a harmless read-only function and request a small result. A compatible client sends back the assistant message with its `tool_calls`, then a `role: tool` message with the matching `tool_call_id` and string content. Each prepared text prompt must fit 8,000 UTF-8 bytes including protocol overhead. [Dot Native can shorten oversized tool output](../README.md#what-happens-when-a-file-or-log-is-large) before review. If the preview omits the middle, request a narrower range before relying on missing details. There is no parallel call support. Set `tool_choice: none` for text only.

### Images and live verification

Attach a PNG or JPEG as inline image data or a hash-verified Hermes native input. Review each preview. Linux uses [Pillow and Tk](../README.md#linux-and-macos) for previews. Explicitly enabled automatic inline image sharing needs Pillow but no display on Linux. **Send pixels** attaches a re-encoded PNG to the shared room after you approve the accompanying text. **OCR only** sends reviewed text instead, using Tesseract on Linux or Vision on macOS. **Reject** stops the request. No automatic fallback. Use up to four single-frame images, each at most 8 MB and 24 megapixels (16,000 pixels per side maximum). Pixel sharing also requires the converted PNG to fit 8 MB. The HTTP adapter limits the entire encoded request to 12 MB. Remote URLs and arbitrary paths are unsupported.

Files may persist even if a later upload or message fails. The [public Dot messaging client](https://github.com/beeper/chatgpt-dots/blob/main/pkg/chatgpt/media.go) documents the upload format; it is not a dependency.

Run `python3 scripts/verify_agent.py` from the repository root for a live test. This posts generated data to your Dot room. Choose **Send pixels** for the text-free color bands, then **Allow once** for the message, the `lookup_fixture` proposal and the result with its call ID and arguments. The test client reads a temporary random value only if the proposed color order matches the image. A pass requires Dot to return that exact value. This tests the loopback adapter, not a desktop client.

The existing dotwake helper reads the local Codex/Hermes login and caches room identification in plugin-data/openai-dot. A non-secret marker lets Hermes discover the provider. No tokens are sent to the placeholder base URL. This uses an undocumented messaging interface, not an OpenAI model API. No token or quota reporting. Do not infer that requests are free. A timed-out POST has uncertain delivery; inspect the room before retrying.

Verify with a unique harmless phrase and check both the actual Dot room and the Hermes API-call log for `model=dot-native provider=openai-dot-native`; correct output alone can be a fallback. Unit tests: `python3 -m unittest discover -s tests`.