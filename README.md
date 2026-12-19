# OpenAI Dot for Hermes Agent

Use **Dot Native** to chat with your existing ChatGPT Dot from [Hermes Agent](https://hermes-agent.nousresearch.com/docs). It sends text directly to your personal Dot chat. You don't need a bridge, a public port, or a scheduled job. Installing it leaves your default model unchanged.

| Provider | Model | Use it for | Hermes tools |
| --- | --- | --- | --- |
| `openai-dot-native` | `dot-native` | Direct text chat in one shared Dot room | No |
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
gh repo clone chryzxc/hermes-openai-dot
cd hermes-openai-dot
bash scripts/install-native.sh
hermes plugins list --plain --enabled | grep openai-dot-native
```

The installer copies the plugin to `~/.hermes/plugins/openai-dot-native/` by default, runs Plugin Doctor, and enables the provider. Look for `enabled` and `openai-dot-native` on the same line. You don't need extra Python packages, Tailscale, an MCP connector, or `scripts/install-plugin.sh`.

### 4. Verify a real Dot reply

This sends a message to your personal Dot chat. Replace `maple-731` with a unique, harmless phrase so you can find the exchange.

```bash
hermes chat --oneshot -Q --provider openai-dot-native -m dot-native --max-turns 1 -q 'Reply only with: maple-731'
```

Expect your phrase in the terminal. Confirm that the new prompt and reply also appear in ChatGPT's Dot chat. You'll see a tag there that helps match replies. Check the latest API calls locally:

```bash
grep -F 'API call #' "${HERMES_HOME:-$HOME/.hermes}/logs/agent.log" | tail -n 3
```

Look for `model=dot-native provider=openai-dot-native` with no later fallback for that request. A correct answer alone doesn't prove Dot handled it. Keep the log private.

### 5. Start chatting

**Terminal:** `hermes chat --provider openai-dot-native -m dot-native`

**Herm desktop:** connect to the gateway and profile from step 3. If the installer asks for a gateway restart, let active work finish and run `hermes gateway restart` on the gateway host. Open a new chat, click the model name beside the message box, and search for `dot-native`. Choose **Dot Native (shared chat only)** (`openai-dot-native`). The shorter `dot` entry uses the old bridge.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| GitHub says `Repository not found` | Run `gh auth status` locally and check the active account and private repository invitation. |
| `no unexpired ChatGPT login` | Refresh the matching login in Codex or sign in again using step 2. The plugin doesn't refresh credentials. |
| No Dot room found | Confirm Dot replied in step 1 and the local login belongs to that account. |
| CLI works but `dot-native` is missing in Herm | Repeat the enabled-plugin check on the active gateway and profile, then reconnect Herm after the gateway reloads. |
| `127.0.0.1:8788`, `dot2api unreachable`, or Claude answered | The port belongs to the legacy bridge. Check the provider on the reply and repeat step 4 with `openai-dot-native`. |
| Timeout or unconfirmed send | Check ChatGPT before retrying. Cancelling the wait doesn't retract a sent message. |

### Privacy and limitations

**Every session shares the same Dot history.** Use one conversation at a time. The plugin sends only the latest user text (up to 8,000 bytes), which may include client metadata. Messages stay in ChatGPT. Avoid sensitive data. Dot keeps its own permissions even though the plugin cannot call Hermes tools. There is no streaming or attachment support.

Two short replies took 4.8 and 5.1 seconds at the provider, about 9–11 seconds including CLI startup. These are individual tests, not a latency guarantee.

To disable the plugin, run `hermes plugins disable openai-dot-native`. To update it, disable it first, pull the latest code, then rerun `bash scripts/install-native.sh`. See [Dot Native details](native/README.md) for credentials, timeouts, and reply matching.

### AI-assisted installation

Paste this into a local assistant that can run commands on your Hermes host. You don't need to clone the repository first.

> Set up Dot Native on the machine and profile running my Hermes Agent. Check Hermes CLI, Git, GitHub CLI and private repository access. Reuse my checkout or run `gh repo clone chryzxc/hermes-openai-dot`. Read the first-time setup in README.md and native/README.md. Pause for me to complete any required sign-in or first Dot chat. Never request or print credentials, room IDs, or raw logs. Preserve my default model. Install only with `bash scripts/install-native.sh`, verify registration, and ask before restarting a busy gateway. Send one harmless unique test to Dot, check the actual provider and fallback status, and tell me how to select it. Don't install the legacy bridge or expose a public endpoint.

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