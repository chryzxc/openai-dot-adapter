# OpenAI Dot Adapter

Use your ChatGPT Dot directly in **Hermes Agent** or connect another app through a local HTTP API. Neither option needs MCP, a tunnel or a public endpoint. The Hermes plugin leaves your default model unchanged.

## Choose your setup

| What do you use? | Start here | What you install |
| --- | --- | --- |
| Hermes Agent CLI | [Copy the Hermes setup prompt](#hermes-agent) or [install manually](#first-time-setup-dot-native) | Dot Native on the Hermes host. No API server. |
| Another app, agent or script | [Copy the client setup prompt](#another-local-client) or [start the local API](#other-clients) | A Python server on `127.0.0.1:8791`. No Hermes required. |

**Before either setup:** Open your personal Dot in [ChatGPT](https://chatgpt.com/), send `Hello` and wait for a reply. You also need a local Codex or Hermes `openai-codex` login for that same account. [Sign-in instructions](#2-sign-in-with-the-same-chatgpt-account). A browser session or an OpenAI API key alone won't work.

> [!IMPORTANT]
> This unofficial adapter uses an undocumented interface. All clients share one persistent Dot conversation. Use one client at a time and keep secrets out of prompts, screenshots and tool results.

### Platforms

Run the [standalone API](#other-clients) on Linux, macOS or [Windows](#windows-powershell) without installing Hermes Agent. The optional Hermes Agent plugin uses Bash on Linux or macOS.

- **Linux:** Text and tool review need no Swift or third-party Python packages. Run in a foreground terminal for approvals. If you started the API in the background as shown below, run `fg` before requesting reviewed actions from a separate client. A service without a terminal cannot approve them.
- **Optional Linux and Windows images:** Install Pillow in the Python environment running the adapter or plugin (`python3 -m pip install Pillow` in a virtual environment). Preview requires a graphical session and Tk with ImageTk. For OCR, install Tesseract. Debian/Ubuntu system Python packages: `python3-pil`, `python3-pil.imagetk`, `python3-tk`, `tesseract-ocr`.
- **macOS:** The native review helper uses Swift and an interactive desktop. Only the separate legacy bridge setup requires a Mac.

[Features](#what-dot-can-do) · [Troubleshooting](#troubleshooting) · [Update or disable](#update-or-disable-dot-native) · [API compatibility](#local-api-compatibility) · [Privacy](SECURITY.md)

## AI-assisted installation

Paste **one** prompt into an assistant with terminal access on the machine that will run the adapter. You don't need to clone the repository first. Complete any interactive sign-in yourself.

### Hermes Agent

```text
Install Dot Native on the host and profile serving my Hermes Agent.
Check Git and the Hermes CLI. Reuse a clean checkout or run:
git clone https://github.com/chryzxc/openai-dot-adapter.git
Read “First-time setup: Dot Native” in README.md and native/README.md.
Confirm my personal Dot has replied and the local login matches that account.
Pause for sign-in if needed. Never display credentials, logs or room IDs.
Record the current default model and provider. From the checkout run:
bash scripts/install-native.sh
Report the profile and gateway checks separately, including skips. Keep my
model defaults, permissions and review settings. Do not install the legacy
bridge, start an API server, set up MCP or restart a busy gateway.
Run the harmless live test from step 4. Verify the new Dot exchange and
check for fallback. Say what you could not verify. Confirm my defaults are
unchanged and show me how to select dot-native.
```

### Another local client

```text
Set up the local API for my Chat Completions client. Ask which client if
unclear. Reuse a clean checkout or run:
git clone https://github.com/chryzxc/openai-dot-adapter.git
Read “Other clients” in README.md. Check Python 3.9+, Git, a local Codex or
Hermes openai-codex login and a working Dot chat on the same account.
Pause for sign-in if needed.
Do not install Hermes, MCP or a tunnel. Run adapter.py on loopback only. Generate
a private session key without printing it. Pass it only to the server and client
through their environment or secure secret storage. Never put secrets in chat,
logs, command arguments or tracked files. Add a non-default Chat Completions
profile for http://127.0.0.1:8791/v1, model dot-native. Check /v1/models, then
send one harmless unique prompt through that profile with retries and fallback
off. Verify a new matching Dot reply. Report discovery and chat separately,
any unsupported features, and how to stop or restart the server.
```

## First-time setup: Dot Native

Run these commands in Bash as your normal user on the **machine running Hermes**. If your client connects to a remote gateway, install on the gateway host. For a custom profile, set `HERMES_HOME` to that profile's directory in the same shell before installing or verifying.

### 1. Get the prerequisites

Install [Git](https://git-scm.com/downloads) and [Hermes Agent](https://hermes-agent.nousresearch.com/docs), then reopen your terminal. The plugin declares Hermes Agent 0.21.4 or newer and was tested on macOS with 1.0.3. You don't need GitHub CLI or a GitHub account.

```bash
git --version
hermes --version
```

Both commands should print a version. Confirm your personal Dot replied to `Hello` in ChatGPT before continuing. The plugin cannot enable Dot for an account without access.

### 2. Sign in with the same ChatGPT account

**Already signed in?** If Codex CLI or Hermes already has a valid `openai-codex` login for your Dot account, skip to step 3. If both are configured, check the Codex CLI account first: the adapter normally uses it to choose a login.

**Need to sign in?** With Hermes installed, run the following and complete the browser sign-in using the account from step 1:

```bash
hermes auth add openai-codex --type oauth
hermes auth status openai-codex
```

This adds a login without changing your default model. Keep login files, tokens and room IDs private.

### 3. Download and install the plugin

From the directory where you keep projects, run:

```bash
git clone https://github.com/chryzxc/openai-dot-adapter.git &&
  cd openai-dot-adapter &&
  bash scripts/install-native.sh
```

Already cloned it? Open the checkout and follow [Update or disable Dot Native](#update-or-disable-dot-native) instead.

The installer copies the plugin into `${HERMES_HOME:-$HOME/.hermes}/plugins/openai-dot-native`, runs Plugin Doctor, enables the provider and verifies it. It configures Dot-specific image support and a 600-second timeout when those settings are missing.

| Installer result | Meaning |
| --- | --- |
| `test_profile ... ok` | This Hermes profile offers `openai-dot-native` → `dot-native`. |
| `test_running_gateway ... ok` | The running gateway lists the model for connected clients. |
| `test_running_gateway ... skipped` | CLI users can continue. For desktop, check the gateway host and profile, then rerun verification when the gateway is ready. |

To repeat the local checks without sending a message or restarting the gateway:

```bash
bash scripts/verify-native.sh
```

<details>
<summary>Why does Hermes show an API key entry?</summary>

Some clients list only explicitly configured providers. The installer adds a non-secret marker named `Dot Native (local session)` so the model appears in the picker. Hermes labels it `api_key`, but it grants no access. Do not replace it with a real key. The login from step 2 authorizes the connection.

</details>

### 4. Verify a real Dot reply

This sends a message to your personal Dot chat. Replace `maple-731` with a unique, harmless phrase so you can find the exchange.

```bash
hermes chat --oneshot -Q --provider openai-dot-native -m dot-native --max-turns 1 -q 'Reply only with: maple-731'
```

Look for the same phrase in the terminal and in a **new** prompt and reply in your ChatGPT Dot chat. The prompt asks Dot to start its reply with a unique tag. The plugin removes that tag before showing you the answer.

Hermes can fall back to another provider. For this request, check the new API-call metadata in `${HERMES_HOME:-$HOME/.hermes}/logs/agent.log` locally for `model=dot-native provider=openai-dot-native` and no later fallback. A correct answer or an old log entry alone isn’t proof. Keep the log private.

### 5. Start chatting

**Terminal:** `hermes chat --provider openai-dot-native -m dot-native`

**Gateway clients:** Connect to the same gateway and profile you installed into. Refresh the model list in a new chat and search for **`dot-native`** across providers. Choose `dot-native` under `openai-dot-native`. The shorter `openai-dot` → `dot` is the legacy bridge, not an alias.

**You're done.** You can skip the local API and legacy bridge. See [how tool calls work](#how-tool-calls-work) or [optional sharing settings](#how-to-avoid-extra-dot-dialogs).

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| Dot sees a file reference instead of the screenshot | Run `bash scripts/install-native.sh` (0.4.3+) to enable native image input specifically for `dot-native`. The verification must report `test_desktop_attachment_review ... ok`. Start a fresh Dot Native chat. Both the live gateway’s two-line `vision_analyze` references and saved `@image:` references must point to intact files in the active profile’s native input cache. Enable [automatic image sharing](native/README.md#automatic-image-sharing) for inline attachments or choose **Send pixels** in the local preview for visual questions. OCR sends text only. |
| GitHub says `Repository not found` | Check the clone URL against `https://github.com/chryzxc/openai-dot-adapter.git`. No invitation is required. |
| `no unexpired ChatGPT login` | Refresh the matching login in Codex or sign in again using step 2. The plugin doesn't refresh credentials. |
| No Dot room found | Confirm Dot replied in step 1 and the local login belongs to that account. |
| Only `openai-dot` → `dot` appears, or the CLI works but your client omits `dot-native` | Upgrade using the commands below. Version 0.1.0 could appear in general listings but not in the explicit provider list. Check the profile and gateway results from `bash scripts/verify-native.sh` on the gateway host. |
| Profile passes, gateway fails or skips | Check the gateway host, `HERMES_HOME`, and `hermes gateway status`. If the gateway still has the old plugin after reload, arrange a restart when it’s idle, then rerun the check. |
| Profile and gateway pass but the row is missing | Confirm your client is connected to that gateway and profile. Refresh the picker in a new chat, check for hidden models, and search for `dot-native` rather than browsing the legacy provider. |
| `127.0.0.1:8788`, `dot2api unreachable`, or Claude answered | The port belongs to the legacy bridge. Check the provider on the reply and repeat step 4 with `openai-dot-native`. |
| Timeout or unconfirmed send | Check ChatGPT before retrying. Cancelling the wait doesn't retract a sent message. |

### Privacy and limitations

**Every session shares the same Dot history.** Use one conversation at a time. The 8,000-byte request budget includes function and parameter names, current text, and any approved OCR or tool result. Messages persist in ChatGPT. Avoid sensitive data. Dot retains its own permissions. [Review the privacy limits and platform requirements](native/README.md#reviewed-function-calls) before using tools.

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

## Other clients

**Skip this section if you installed Dot Native for Hermes.** For other clients, use PowerShell or Bash on a trusted single-user machine with Git and Python 3.9+. Confirm your personal Dot has replied and your local Codex or Hermes login matches that account. You don't need to install Hermes if you already use Codex CLI.

### Windows PowerShell

Use the standalone API directly on Windows. You don't need WSL or the Bash plugin installer. If you already cloned the repository, skip the first two lines and open PowerShell in the checkout.

```powershell
git clone https://github.com/chryzxc/openai-dot-adapter.git
cd openai-dot-adapter
py -3 -m venv .venv
$env:DOT_ADAPTER_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
$server = Start-Process -FilePath .\.venv\Scripts\python.exe -ArgumentList 'adapter.py' -PassThru
```

Once the server is listening, check discovery in the original PowerShell window:

```powershell
(Invoke-RestMethod http://127.0.0.1:8791/v1/models -Headers @{Authorization = "Bearer $env:DOT_ADAPTER_KEY"}).data.id
```

Expect `dot-native`. Use the client settings in step 4 below. Keep the server console open for reviews. When finished, run `Stop-Process -InputObject $server` and `Remove-Item Env:DOT_ADAPTER_KEY`. CI checks the local endpoint, not a live Dot account or interactive console.

### Linux and macOS (Bash)

**1. Download the adapter.** If you already have the checkout, open it and skip this block.

```bash
git clone https://github.com/chryzxc/openai-dot-adapter.git && cd openai-dot-adapter
```

**2. Start the server.** Stay in this shell for the remaining steps. The generated key is for this local server only.

```bash
export DOT_ADAPTER_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
python3 adapter.py &
adapter_pid=$!
```

**3. Check model discovery.** Once the server is listening, run this in the same shell. Expect `['dot-native']`. This does not send a message to Dot:

```bash
python3 - <<'PY'
import json, os, urllib.request
req = urllib.request.Request('http://127.0.0.1:8791/v1/models',
    headers={'Authorization': 'Bearer ' + os.environ['DOT_ADAPTER_KEY']})
with urllib.request.urlopen(req, timeout=5) as response:
    print([m['id'] for m in json.load(response)['data']])  # expect dot-native
PY
```

**4. Connect a local, non-browser client.** Start it from the same shell and configure a separate profile:

| Setting | Value |
| --- | --- |
| Base URL | `http://127.0.0.1:8791/v1` |
| Model | `dot-native` |
| Bearer key | The value of `DOT_ADAPTER_KEY`. For an OpenAI SDK client, prefix its launch command with `OPENAI_API_KEY="$DOT_ADAPTER_KEY"`. |

Keep the key private. Disable retries and fallback for the test, send a unique harmless phrase and confirm the new exchange in your personal Dot chat. Discovery alone does not verify the login.

**Stop the server** in the same shell when finished. Repeat step 2 to restart with a new key.

```bash
kill "$adapter_pid"
unset DOT_ADAPTER_KEY adapter_pid
```

### Local API compatibility

Use `dot-native`, set `api_key` from `DOT_ADAPTER_KEY`, and disable retries and fallback. The clients below are optional. Text requests use only the Python standard library. See [Platforms](#platforms) for optional image dependencies.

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

## Tested clients

| Client | How to connect | What was tested |
| --- | --- | --- |
| Hermes Agent CLI | [Install Dot Native](#first-time-setup-dot-native) and select `dot-native`. No HTTP server needed. | [Live coding test](#live-coding-test) with file edits, tests and a push to a local Git remote. |
| Apps and scripts using OpenAI or Anthropic SDKs | [Run the local API](#other-clients) and point the SDK at the [matching endpoint](#local-api-compatibility). | Text and tool calls with simulated Dot replies. The API supports subsets of Chat Completions, Responses and Messages. |
| OpenCode | [Configure a custom provider](#opencode) using the local API. | OpenCode 1.18.11 with a simulated Dot reply. |

## What Dot can do

| Feature | Support | How it works |
| --- | :---: | --- |
| Chat in Hermes Agent | ✅ | Select `dot-native` in the Hermes CLI without changing your default model. |
| Image understanding | ✅ | Ask Dot about an inline PNG or JPEG, such as a screenshot of an error. |
| [Automatic image sharing](native/README.md#automatic-image-sharing) | ✅ | Opt in per Hermes profile to send eligible inline images without a prompt each time. Tool review has a separate setting. |
| Screenshot text recognition (OCR) | ✅ | Extract text locally and review it before sharing it with Dot. |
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

## Hermes Agent

Hermes runs tools and controls approvals. Keep the same native client for a tool
chain: each result must match its pending call and can be sent only once.
Pending calls expire after 30 minutes or when the client is replaced. The plugin
limits each chain to 16 calls and each prepared text prompt to 8,000 UTF-8 bytes.
These checks are local. All clients still use the same persistent Dot room.

Use **Dot Native** to chat with your existing ChatGPT Dot from [Hermes Agent](https://hermes-agent.nousresearch.com/docs). It sends text directly to your personal Dot chat. You don't need a bridge, a public port, or a scheduled job. Installing it leaves your default model unchanged.

| Provider | Model | Use it for | Hermes tools |
| --- | --- | --- | --- |
| `openai-dot-native` | `dot-native` | Shared Dot room and image sharing or local OCR | Reviewed function calls on Linux and macOS |
| `openai-dot` | `dot` | [Legacy bridge](#legacy-bridge) with a self-hosted task queue and public MCP connector | Yes, run locally by Hermes |

Both providers are experimental. They use an undocumented ChatGPT interface, and quota accounting is unverified.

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

## Project resources

[Getting help](SUPPORT.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)
