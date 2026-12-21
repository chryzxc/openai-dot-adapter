# OpenAI Dot Adapter

Use your ChatGPT Dot from a coding agent, a local app or a script. Connect through the **local HTTP API** or select **Dot Native** in Hermes Agent. Neither path requires MCP, a tunnel or a public endpoint.

| Client | How to connect | What was tested |
| --- | --- | --- |
| Apps and scripts using OpenAI or Anthropic SDKs | [Run the local API](#other-clients) and point the SDK at the [matching endpoint](#local-api-compatibility). | Text and tool calls with simulated Dot replies. The API supports subsets of Chat Completions, Responses and Messages. |
| OpenCode | [Configure a custom provider](#opencode) using the local API. | OpenCode 1.18.11 with a simulated Dot reply. |
| Hermes Agent (Herm or CLI) | [Install Dot Native](#first-time-setup-dot-native) and select `dot-native`. No HTTP server needed. | [Live coding test](#live-coding-test) with file edits, tests and a push to a local Git remote. |

**Experimental:** This unofficial adapter uses an undocumented interface. All clients share one persistent Dot room. Use one client at a time and keep secrets out of prompts, screenshots and tool results.

[Choose your setup](#choose-your-setup) · [AI-assisted installation](#ai-assisted-installation) · [API limitations](#limits-and-verification) · [Hermes quiet mode](#how-to-avoid-extra-dot-dialogs)

## What Dot can do

| Feature | Support | How it works |
| --- | :---: | --- |
| Chat in Hermes Agent | ✅ | Select `dot-native` in Herm or the Hermes CLI without changing your default model. |
| Image understanding | ✅ | Ask Dot about an inline PNG or JPEG, such as a screenshot of an error. |
| [Automatic image sharing](native/README.md#automatic-image-sharing) | ✅ | Opt in per Hermes profile to send eligible inline images without a prompt each time. Tool review has a separate setting. |
| Screenshot text recognition (OCR) | ✅ | Extract text on your Mac and review it before sharing it with Dot. |
| [Tool calling](native/README.md#reviewed-function-calls) | ✅ | Dot can request a tool the client offers. Adapter review is on by default and optional in Hermes. The client enforces its own permissions. |
| [Agentic coding](#live-coding-test) | ✅ | With file and terminal tools enabled, Dot can reproduce a bug, edit files, run tests and use Git through Hermes. |
| Multi-step tasks | ✅ | Return a matching tool result so Dot can answer or request the next step. Each chain allows up to 16 calls, one per turn. |
| [Large tool results](#how-dot-works-in-hermes) | ✅ | Dot Native keeps the beginning and end of long output and marks the missing middle. |
| Tool result checks | ✅ | The adapter rejects reused, expired or mismatched results. Pending calls expire after 30 minutes. |
| [Local sessions](#optional-local-sessions) | ✅ | The optional HTTP server can remember up to four recent text exchanges per named session. |
| [Other AI clients](#other-clients) | ✅ | The local API supports subsets of OpenAI Chat Completions, OpenAI Responses and Anthropic Messages. |
| Token-by-token streaming | ❌ | The adapter sends streaming events only after Dot finishes replying. |
| Separate Dot conversations | ❌ | All clients share one persistent Dot room. Resetting a local session does not erase that history. |

## How tool calls work

Dot proposes a function from the list your client supplies. The adapter validates the request, but the client decides whether to run it. For example, if Dot asks to run tests, the client runs the command and sends back the result with the matching call ID. Dot can then suggest a fix or request another tool. The HTTP server never runs the proposed command itself.

The local API uses [reviewed calls](native/README.md#reviewed-function-calls). The optional quiet mode below applies only to the native Hermes plugin.

## How Dot works in Hermes

1. **Hermes sends the current turn.** Dot Native sends your message, eligible images and a list of available functions to your existing ChatGPT Dot room. It doesn't copy the full Hermes transcript or system prompt. The room keeps its own history, even across local sessions.
2. **Dot answers or requests one tool.** The plugin checks the proposed function and arguments against the tools Hermes offered. Hermes decides whether to run it under your existing permissions.
3. **Hermes returns the result.** The plugin matches it to the pending call and accepts it only once. Dot can answer or ask for the next tool, up to 16 calls in a chain.

### Live coding test

Dot Native 0.5.4 completed a Python bug fix in a disposable Git repository. The task was to merge overlapping and touching time slots without losing nested intervals or changing the input list.

| Step | Observed result |
| --- | --- |
| Reproduce | Dot read both files and ran the suite. One of two tests failed. |
| Fix | Dot changed the merge logic and added tests for input mutation and disjoint intervals. All four tests passed. |
| Deliver | Dot reviewed the diff, committed the changes and pushed to a local Git remote. The remote and local commit IDs matched. |
| Verify independently | A fresh clone passed all four tests and 10,000 randomized comparisons against a separate reference implementation. Reintroducing the in-place sort caused the new mutation test to fail. |

The live run used 13 Hermes tool calls in 124 seconds without manual intervention. It allowed reads and writes to two files and a fixed set of test and Git commands. It did not test GitHub authentication, unrestricted shell access or a large repository.

### What happens when a file or log is large?

Hermes uses a **128,000-token local context window** for `dot-native`. The plugin separately limits each prepared text prompt to **8,000 UTF-8 bytes**, including the function list and JSON formatting. Shortening chat history won't make a single large terminal result fit.

Dot Native first lists only required parameter names. If needed, it can omit the repeated call arguments or send a preview of the result with the middle clearly marked as missing. Hermes keeps the original result. For example, Dot can see the first lines of a test log and the final failure summary, then request a narrower range for the stack trace. This doesn't trim your request or change the standalone HTTP server. A request or tool list that can't fit can still fail.

### How to avoid extra Dot dialogs

Enable both profile settings described in [Automatic image sharing](native/README.md#automatic-image-sharing) and [Reviewed function calls](native/README.md#reviewed-function-calls): `auto-images` and `auto-tools`. Together they suppress Dot's own dialogs across reinstalls. Unmatched file references stop with an inline error. Hermes permissions still apply. Images and tool output can go directly to the shared room, so keep secrets out of both.

## Choose your setup

| I want to… | Start here | What runs locally |
| --- | --- | --- |
| Pick Dot in Herm or the Hermes CLI | [Install Dot Native](#first-time-setup-dot-native) | A provider plugin on the Hermes host |
| Connect a different agent or app | [Run the local API](#other-clients) | A Python server on `127.0.0.1:8791` |
| Have an AI assistant handle setup | [Copy a setup prompt](#ai-assisted-installation) | Only the integration you choose |

**Before you start:** Open your personal Dot in ChatGPT and get a reply. Use the same account for your local Codex or Hermes `openai-codex` login. A browser login or an OpenAI API key alone won't work. All clients share one persistent Dot conversation. Use one at a time and keep sensitive material out of test prompts. Reviewed function calls and screenshot OCR need an interactive Mac with Swift (`swift --version`). The client executes tools and enforces permissions.

## AI-assisted installation

Copy **one** prompt into an assistant with terminal access on the target machine. Complete sign-in yourself if prompted. You don't need to clone the repo first.

### Hermes Agent or Herm desktop

```text
Set up Dot Native on the host and profile serving my Hermes Agent. Check Git,
GitHub CLI, Hermes CLI and access to chryzxc/openai-dot-adapter. Reuse a clean
checkout or run gh repo clone chryzxc/openai-dot-adapter. Read README.md and
native/README.md. Confirm my Dot has replied and I have a matching local login.
Pause for interactive sign-in if needed. Never display credentials, raw logs or
room IDs. Record the default provider and model, then run from the repo root:
  bash scripts/install-native.sh
  bash scripts/verify-native.sh
Use only the installer's picker marker. Keep defaults and review settings intact.
Do not set up MCP, run the legacy bridge, or restart a busy gateway. Report each
check separately, including skips. Send one harmless unique test as in step 4.
Confirm the matching Dot exchange and provider without fallback, or say what you
could not verify. Check defaults again and tell me how to select dot-native.
```

### Another local client

```text
Set up chryzxc/openai-dot-adapter for my local Chat Completions client. Ask
which client if unclear. Reuse the checkout or clone with gh repo clone
chryzxc/openai-dot-adapter. Read “Other clients” in README.md. Check Python 3.9+,
the matching Codex login and initialized Dot chat. Pause for sign-in if needed.
Do not install Hermes, MCP or a tunnel. Run adapter.py on loopback only. Generate
a private session key without printing it. Pass it only to the server and client
through their environment or secure secret storage. Never put secrets in chat,
logs, command arguments or tracked files. Add a non-default Chat Completions
profile for http://127.0.0.1:8791/v1, model dot-native. Check /v1/models, then
send one harmless unique prompt through that profile with retries and fallback
off. Verify a new matching Dot reply. Report discovery and chat separately,
any unsupported features, and how to stop or restart the server.
```

## Other clients

Use a trusted single-user machine with Python 3.9+, an existing Codex or Hermes OpenAI Codex login, and an initialized personal Dot conversation on the same account. With GitHub CLI signed in to an account that has private repo access, run these commands in Bash. Skip the clone if you already have the checkout.

```bash
gh repo clone chryzxc/openai-dot-adapter
cd openai-dot-adapter
export DOT_ADAPTER_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
python3 adapter.py &
adapter_pid=$!
```

Once the server is listening, check discovery in the **same shell**. This does not send anything to Dot:

```bash
python3 - <<'PY'
import json, os, urllib.request
req = urllib.request.Request('http://127.0.0.1:8791/v1/models',
    headers={'Authorization': 'Bearer ' + os.environ['DOT_ADAPTER_KEY']})
with urllib.request.urlopen(req, timeout=5) as response:
    print([m['id'] for m in json.load(response)['data']])  # expect dot-native
PY
```

Configure a local non-browser client with base URL `http://127.0.0.1:8791/v1`, model `dot-native`, and the same bearer key. For a client launched from the same shell, use `OPENAI_API_KEY="$DOT_ADAPTER_KEY"` for that client only. Do not print or commit the key. Send a unique harmless phrase through the client and confirm a new reply in Dot. To stop the background server in that shell, run `kill "$adapter_pid"` and `unset DOT_ADAPTER_KEY`. Generate a fresh key on restart. Hermes does not need this server.

### Local API compatibility

Use `dot-native`, set `api_key` from `DOT_ADAPTER_KEY`, and disable retries and fallback. The clients below are optional. The server uses only the Python standard library.

| Format | Endpoint | SDK base URL | Auth |
| --- | --- | --- | --- |
| Discovery | `GET /v1/models` | `http://127.0.0.1:8791/v1` | Bearer |
| Chat Completions | `POST /v1/chat/completions` | `http://127.0.0.1:8791/v1` | Bearer |
| [OpenAI Responses](https://platform.openai.com/docs/api-reference/responses/create) | `POST /v1/responses` | `http://127.0.0.1:8791/v1` | Bearer |
| [Anthropic Messages](https://platform.claude.com/docs/en/api/messages/create) | `POST /v1/messages` | `http://127.0.0.1:8791` | `x-api-key` or Bearer |

### OpenCode

Merge this provider into `opencode.json` without replacing other settings. Run `opencode run -m dotlocal/dot-native "Say hello"` in the shell where you exported the key. Tested with OpenCode 1.18.11 against a simulated Dot reply. Check [provider configuration](https://opencode.ai/docs/providers/) for other versions.

```json
{
  "provider": {
    "dotlocal": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Dot",
      "options": {"baseURL": "http://127.0.0.1:8791/v1", "apiKey": "{env:DOT_ADAPTER_KEY}"},
      "models": {"dot-native": {"name": "Dot Native"}}
    }
  }
}
```

### Optional local sessions

Send `X-Dot-Session: project-a` on every request for a task. With the Python SDKs, pass `extra_headers={"X-Dot-Session": "project-a"}` to each create call. Use 1–64 ASCII letters, digits, underscores or hyphens. Omit the header to keep no local text history.

The server keeps up to four plain-text exchanges per name in memory. It adds the newest complete exchanges that fit the 8,000-byte prompt budget, never dropping the current request to make room. Image turns and tool results are not saved as history. The server keeps up to 128 histories and expires them after 30 minutes of inactivity.

Return the original function call and its result together, using the same session header (or none). Each call ID is single-use, expires after 30 minutes and must match the issued function name and arguments. You can correct a rejected input before delivery. After a timeout, check the room before starting over. A named session can have one outstanding call; chains stop at 16 calls. The server allows 128 pending calls in total.

To abandon a task, send `DELETE /v1/session` with bearer authentication and the same `X-Dot-Session` header. This clears that name’s local history and pending call. Restarting clears all local state. **Neither action clears the shared Dot room.** Names are not access controls or separate upstream conversations.

### Limits and verification

- Text, inline PNG/JPEG and one [reviewed function call](native/README.md#reviewed-function-calls) per turn. The client runs the tool. Include the original user turn, returned call and matching text result in order. Automatic image sharing is Hermes-only.
- One request at a time, one persistent Dot room. `store=false` does not erase Dot history. By default, only the current turn or reviewed result goes to Dot. Named sessions can also send recent text exchanges. Chat Completions omits system prompts. Responses and Messages reject separate system/developer instructions, hosted tools and server-managed conversation state. Keep permissions in the client.
- SSE events arrive **after** Dot finishes. Usage is unknown (null or zero placeholders). Output limits and sampling settings are not enforced. No parallel calls, WebSockets or guarantee of Codex CLI or Claude Code compatibility.
- Run `python3 -m unittest discover -s tests` for local tests. Run `python3 checks/client_compat.py` with OpenCode installed, or `python3 checks/client_compat.py sdk` with OpenAI and Anthropic Python SDKs. Both use real clients and the loopback server with simulated Dot replies.

## Hermes Agent

Hermes runs tools and controls approvals. Keep the same native client for a tool
chain: each result must match its pending call and can be sent only once.
Pending calls expire after 30 minutes or when the client is replaced. The plugin
limits each chain to 16 calls and each prepared text prompt to 8,000 UTF-8 bytes.
These checks are local. All clients still use the same persistent Dot room.

Use **Dot Native** to chat with your existing ChatGPT Dot from [Hermes Agent](https://hermes-agent.nousresearch.com/docs). It sends text directly to your personal Dot chat. You don't need a bridge, a public port, or a scheduled job. Installing it leaves your default model unchanged.

| Provider | Model | Use it for | Hermes tools |
| --- | --- | --- | --- |
| `openai-dot-native` | `dot-native` | Shared Dot room and macOS image sharing or local OCR | Reviewed function calls on macOS |
| `openai-dot` | `dot` | [Legacy bridge](#legacy-bridge) with a self-hosted task queue and public MCP connector | Yes, run locally by Hermes |

Both providers are experimental. They use an undocumented ChatGPT interface, and quota accounting is unverified.

## First-time setup: Dot Native

Run these steps in Bash as your normal user **on the machine running Hermes Agent**. If Herm connects to a remote gateway, install there, not just on the laptop displaying the chat. The commands assume the default profile. For a custom profile, set `HERMES_HOME` to its Hermes directory first and use the same profile throughout.

### 1. Get the prerequisites

- Install [Hermes Agent with the CLI](https://hermesagent.com/docs/getting-started/installation), then reopen your terminal. The plugin installation was tested on macOS with Hermes Agent 1.0.3.
- Install [Git](https://git-scm.com/downloads) and the [GitHub CLI](https://cli.github.com/). This repository is private. Ask the owner for read access and accept the invitation before cloning.
- Open [ChatGPT](https://chatgpt.com/) with an account that has Dot. Open your personal Dot chat, send `Hello`, and wait for a reply. The plugin cannot enable Dot for an account that lacks access.

Check that all three commands are available:

```bash
hermes --version
git --version
gh --version
```

### 2. Sign in with the same ChatGPT account

A browser session alone isn't enough. Skip this step if you already have a valid local Codex login or Hermes `openai-codex` OAuth login for the Dot account. Otherwise run:

```bash
hermes auth add openai-codex --type oauth
hermes auth status openai-codex
```

Complete the browser sign-in with the account from step 1. This adds a credential without making Codex your default model. An API key won't work. If you also use the Codex CLI, check its account: the plugin normally uses that account to choose a login. It reads existing credentials and caches the room ID locally. Never paste tokens, login files, or room IDs into chat.

### 3. Download and install the plugin

If GitHub CLI isn't signed in, run `gh auth login` and choose the GitHub account with repository access. From your projects directory:

```bash
gh repo clone chryzxc/openai-dot-adapter
cd openai-dot-adapter
bash scripts/install-native.sh
hermes plugins list --plain --enabled | grep openai-dot-native
```

The installer runs Plugin Doctor, enables `openai-dot-native` under `${HERMES_HOME:-$HOME/.hermes}/plugins/`, and checks that Hermes offers `dot-native`. It doesn't change your default model. No extra Python packages, bridge, Tailscale, or MCP connector are required.

**Why there’s an auth entry:** Herm only lists providers you’ve explicitly configured. The installer registers a non-secret marker named `Dot Native (local session)` with `hermes auth add`. Hermes labels it `api_key`, but it grants no access. The plugin never sends it to ChatGPT. Don’t replace it with a real key or token. Your login from step 2 is what lets Dot reply.

The installer runs these checks automatically. To repeat them without sending a message or restarting the gateway:

```bash
bash scripts/verify-native.sh
```

- `test_profile ... ok` means the selected Hermes profile lists `openai-dot-native` → `dot-native` as an explicit choice.
- `test_running_gateway ... ok` means the running gateway returns it through Herm’s `model.options` request. **Skipped** means no ready local gateway was found for that profile. That’s fine for CLI-only use, but it doesn’t verify desktop availability. Run the check on the host serving Herm once the gateway is ready.

No local check tests your ChatGPT login. Do that next.

### 4. Verify a real Dot reply

This sends a message to your personal Dot chat. Replace `maple-731` with a unique, harmless phrase so you can find the exchange.

```bash
hermes chat --oneshot -Q --provider openai-dot-native -m dot-native --max-turns 1 -q 'Reply only with: maple-731'
```

Look for the same phrase in the terminal and in a **new** prompt and reply in your ChatGPT Dot chat. The prompt asks Dot to start its reply with a unique tag. The plugin removes that tag before showing you the answer.

Hermes can fall back to another provider. For this request, check the new API-call metadata in `${HERMES_HOME:-$HOME/.hermes}/logs/agent.log` locally for `model=dot-native provider=openai-dot-native` and no later fallback. A correct answer or an old log entry alone isn’t proof. Keep the log private.

### 5. Start chatting

**Terminal:** `hermes chat --provider openai-dot-native -m dot-native`

**Herm desktop:** Connect to the same gateway and profile you installed into. Start a new chat, click the model name beside the message box, refresh the model list, and search for **`dot-native`** across providers. Choose `dot-native` under `openai-dot-native`. The shorter `openai-dot` → `dot` is the legacy bridge, not an alias.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| Dot sees a file reference instead of the screenshot | Run `bash scripts/install-native.sh` (0.4.3+) to enable native image input specifically for `dot-native`. The verification must report `test_desktop_attachment_review ... ok`. Start a fresh Dot Native chat. Both the live gateway’s two-line `vision_analyze` references and saved `@image:` references must point to intact files in the active profile’s native input cache. Enable [automatic image sharing](native/README.md#automatic-image-sharing) for inline attachments or choose **Send pixels** in the local preview for visual questions. OCR sends text only. |
| GitHub says `Repository not found` | Run `gh auth status` locally and check the active account and private repository invitation. |
| `no unexpired ChatGPT login` | Refresh the matching login in Codex or sign in again using step 2. The plugin doesn't refresh credentials. |
| No Dot room found | Confirm Dot replied in step 1 and the local login belongs to that account. |
| Only `openai-dot` → `dot` appears, or the CLI works but Herm omits `dot-native` | Upgrade using the commands below. Version 0.1.0 could appear in general listings but not Herm’s explicit list. Check both results from `bash scripts/verify-native.sh` on the gateway host. |
| Profile passes, gateway fails or skips | Check the gateway host, `HERMES_HOME`, and `hermes gateway status`. If the gateway still has the old plugin after reload, arrange a restart when it’s idle, then rerun the check. |
| Both checks pass but the row is missing | Confirm Herm is connected to that gateway and profile. Refresh the picker in a new chat, check for hidden models, and search for `dot-native` rather than browsing the legacy provider. |
| `127.0.0.1:8788`, `dot2api unreachable`, or Claude answered | The port belongs to the legacy bridge. Check the provider on the reply and repeat step 4 with `openai-dot-native`. |
| Timeout or unconfirmed send | Check ChatGPT before retrying. Cancelling the wait doesn't retract a sent message. |

### Privacy and limitations

**Every session shares the same Dot history.** Use one conversation at a time. The 8,000-byte request budget includes function and parameter names, current text, and any approved OCR or tool result. Messages persist in ChatGPT. Avoid sensitive data. Dot retains its own permissions. [Review the privacy limits and macOS requirements](native/README.md#reviewed-function-calls) before using tools.

Two short replies took 4.8 and 5.1 seconds at the provider, about 9–11 seconds including CLI startup. These are individual tests, not a latency guarantee.

### Update or disable Dot Native

From the same checkout and profile, update in place. You don’t need to disable the plugin first. Rerunning the installer reuses its marker.

```bash
git pull --ff-only
bash scripts/install-native.sh
```

To stop using Dot Native, switch any active Dot chats to a different model, then run:

```bash
hermes plugins disable openai-dot-native
# Optional: remove only the picker registration, not your ChatGPT login.
hermes auth remove openai-dot-native 'Dot Native (local session)'
```

See [Dot Native details](native/README.md) for reply matching, credentials, and timeouts.

## Legacy bridge

The rest of this guide applies only to `openai-dot` (`dot`). Skip it for Dot Native. The bridge sends conversation context and tool definitions through a queue. Keep its connector URL private: it contains a secret. Never commit credentials or bridge state.

### How it works

```
Hermes chat ──(openai-dot provider plugin)──▶ dot2api bridge on 127.0.0.1:8788 ──▶ task queue "dot"
     ▲                                                 ▲
     │ runs the tool calls locally                     │ MCP over https://<mac>.ts.net/mcp/<token>
     │                                                 │ (Tailscale Funnel, port 443)
     └──────── task result: tool calls or answer ◀── ChatGPT dot (claims and completes tasks)
                                                       ▲
                     dotwake.py posts one fixed "check the queue" message to the dot's chat
```

1. Each Hermes model turn becomes one **task** on the bridge: the conversation plus the tool list.
2. The plugin **wakes the dot** by sending a short message to its chat that names the waiting task, because
   dot's own MCP event subscription stops after the first alert.
3. The dot claims the task through its connector and completes it with JSON: either tool calls or a final answer.
4. Hermes runs the tool calls on your machine and sends the results back as the next task. A tool-using turn
   therefore costs two or more dot tasks.

Full detail: [docs/architecture.md](docs/architecture.md).

### Bridge setup

| Step | Command | Time |
| --- | --- | --- |
| 1. Install the plugin | `bash scripts/install-plugin.sh` | seconds |
| 2. Install the bridge (from Terminal.app) | `bash scripts/install-bridge.sh` | 1 min |
| 3. Publish it on your Tailscale address | `bash scripts/expose.sh` | 1 min |
| 4. Copy and test the connector address | `bash scripts/connector-url.sh --check` | seconds |
| 5. Add the connector to ChatGPT and give the dot its instructions | manual, see [setup](docs/setup.md#5-add-the-connector-in-chatgpt) | 3 min |
| 6. Prove it end to end | `bash scripts/verify.sh` | ~1 min |

Step-by-step guide: [docs/setup.md](docs/setup.md). Letting an AI agent do it for you:
[docs/ai-setup.md](docs/ai-setup.md) has a prompt you paste into Hermes, Claude Code or Codex.

### Day-to-day

| Need | Command |
| --- | --- |
| Use dot in a chat | `hermes chat --provider openai-dot -m dot` (or pick it with `/model`) |
| Quick health check | `bash scripts/verify.sh` (lean) or `bash scripts/verify.sh --full` (your rules, memory, all tools) |
| Two chats at once | `bash scripts/concurrency-test.sh 2` |
| Daily silent check | `scripts/health-check.sh`, scheduled as a Hermes cron job ([operations](docs/operations.md#daily-health-check)) |
| Rotate tokens | `bash scripts/rotate-token.sh api` (automatic) or `bash scripts/rotate-token.sh dot` (needs a new connector) |
| Update the plugin after a pull | `bash scripts/install-plugin.sh` |
| Uninstall the bridge provider | `bash scripts/uninstall.sh [--purge]` |
| Unit tests | `python3 -m unittest discover -s tests` |

### What to expect

Measured on this setup (Mac mini, dot on a ChatGPT Plus account, December 2026):

| | Result |
| --- | --- |
| One dot task ("hey", after the task-naming wake) | 12–19 s from submission (CLI adds ~5 s startup) |
| One dot task before the task-naming wake | 22–60 s (the dot listed every payload first) |
| Lean end-to-end check (read a file, answer) | 35–57 s, 2 dot tasks |
| Normal chat (rules, memory, full tool list) | 44 s, 2 dot tasks |
| Two chats at the same time | both correct, 57 s total, 4 dot tasks |
| Request size, normal chat | ~87 KB of the bridge's 128 KiB limit (was ~104 KB before compact tool descriptions) |

Good fit: background or batch work where a minute per step is fine. Poor fit: interactive coding with many
quick tool calls.

### Known limits

- **Unofficial wake path.** `dotwake.py` uses ChatGPT's private web backend with your existing Codex/ChatGPT
  login. OpenAI can change or block it at any time. See [docs/security.md](docs/security.md).
- **Your Mac must be on**, signed in to Tailscale, with the bridge running (a LaunchAgent restarts it).
- **Usage accounting is unverified.** We have not proven whether dot tasks count against the same ChatGPT
  allowance as Codex.
- **Images and audio** are dropped from requests (replaced by a note); dot2api carries text only.
- **Context**: Hermes is told the model has 64K tokens; the plugin trims old turns and long tool outputs to fit
  the bridge's 128 KiB request limit.

### Bridge repository layout

| Path | What |
| --- | --- |
| `__init__.py`, `plugin.yaml` | Hermes provider registration (`openai-dot`, model `dot`) |
| `dotclient.py` | Hermes ⇄ dot2api translation, polling, trimming, wake scheduling |
| `dotwake.py` | Standard-library wake sender (one host, one message template with a validated task id) |
| `scripts/` | Install, expose, verify, health check, rotation, uninstall |
| `tests/` | Standard-library unit tests |
| `docs/` | Setup, AI setup, architecture, operations, security, troubleshooting |

The bridge itself is [Pluviobyte/dot2api](https://github.com/Pluviobyte/dot2api) (MIT), installed at the pinned,
reviewed commit `66a7615`; it is not vendored here.