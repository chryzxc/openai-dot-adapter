# OpenAI Dot for Hermes Agent

Use **Dot Native** to chat with your existing ChatGPT Dot from [Hermes Agent](https://hermes-agent.nousresearch.com/docs). It sends text directly to your personal Dot chat. You don't need a bridge, a public port, or a scheduled job. Installing it leaves your default model unchanged.

| Provider | Model | Use it for | Hermes tools |
| --- | --- | --- | --- |
| `openai-dot-native` | `dot-native` | Direct text chat in one shared Dot room | No |
| `openai-dot` | `dot` | [Legacy bridge](#legacy-bridge) with a self-hosted task queue and public MCP connector | Yes, run locally by Hermes |

Both providers are experimental. They use an undocumented ChatGPT interface, and quota accounting is unverified.

## Quick start: Dot Native

You need Hermes Agent, an existing local Codex or Hermes OpenAI Codex login, and a Dot chat on the same account. If you haven't used Dot yet, send it a message in ChatGPT first. From the repository root:

```bash
bash scripts/install-native.sh
hermes chat --provider openai-dot-native -m dot-native
```

In a new Hermes chat, choose **Dot Native (shared chat only)** → **dot-native**. To verify routing, send a unique, harmless phrase. Check for the exchange in ChatGPT and `model=dot-native provider=openai-dot-native` in the Hermes API-call log. A configured fallback can also answer, so a reply alone isn't proof.

**Every session shares the same Dot history.** Use one conversation at a time. The plugin sends only the latest user text (up to 8,000 bytes), which may include client metadata. Messages stay in ChatGPT. Avoid sensitive data. Dot keeps its own permissions even though the plugin cannot call Hermes tools. There is no streaming or attachment support.

Two short replies took 4.8 and 5.1 seconds at the provider, about 9–11 seconds including CLI startup. These are individual tests, not a latency guarantee.

To disable the plugin, run `hermes plugins disable openai-dot-native`. To update it, disable it first, pull the latest code, then rerun `bash scripts/install-native.sh`. See [Dot Native details](native/README.md) for credentials, timeouts, and reply matching.

### AI-assisted installation

Give your local assistant this instruction from the checkout:

> Read native/README.md. Install only openai-dot-native with scripts/install-native.sh. Preserve my default model. Verify registration and test one harmless phrase using dot-native. Confirm the provider in the Hermes log and report any fallback. Don't print credentials or room IDs, install the legacy bridge, or expose a public endpoint.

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