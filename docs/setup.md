# Setup

About 10 minutes on a Mac that already runs Hermes. Every script is safe to run again: it keeps existing
credentials and skips work that is already done.

## Prerequisites

| Need | Check |
| --- | --- |
| macOS (Apple silicon or Intel) | `uname` prints `Darwin` |
| Hermes Agent ≥ 0.21.4 | `hermes --version` |
| `git`, `curl`, `python3`, `sqlite3` | ship with macOS / Xcode tools |
| [`uv`](https://docs.astral.sh/uv/) | `uv --version` (`brew install uv`) |
| Tailscale, signed in, with Funnel allowed for this machine | `tailscale status` |
| A ChatGPT account with a dot, and the Codex app or CLI signed in to **the same account** | `~/.codex/auth.json` exists |
| GitHub CLI (only to clone this private repo) | `gh auth status` |

The Codex login matters: `dotwake.py` reuses it to message the dot. If ChatGPT and Codex are signed in to
different accounts, the wake goes to the wrong dot and tasks sit in `queued`.

```bash
gh repo clone chryzxc/openai-dot-adapter ~/Projects/openai-dot-adapter
cd ~/Projects/openai-dot-adapter
```

## 1. Install the plugin

```bash
bash scripts/install-plugin.sh
```

Copies `__init__.py`, `dotclient.py`, `dotwake.py` and `plugin.yaml` into `~/.hermes/plugins/openai-dot/` and
enables the plugin. Check: `hermes plugins list` shows `openai-dot … enabled … 0.3.0`.

## 2. Install the bridge

Run this **from Terminal.app**, not from inside a Hermes chat: Hermes refuses `launchctl` calls made by its own
gateway.

```bash
bash scripts/install-bridge.sh
```

It does four things:

1. Clones `Pluviobyte/dot2api` into `~/.hermes/plugin-data/openai-dot/dot2api` at the pinned commit and builds
   its virtual environment with `uv sync --frozen`.
2. Creates the bridge database and encryption key in `…/openai-dot/data/` (mode 700) and two tokens, saved in
   `…/openai-dot/setup.json` (mode 600):
   - `api_key`: what Hermes uses to submit tasks;
   - `dot_token`: what the ChatGPT connector uses; it is part of the connector address.
   Tokens last 90 days by default (`DOT2API_TOKEN_TTL_DAYS`, max 365).
3. Writes and loads a LaunchAgent that runs `dot2api serve` on **127.0.0.1:8788 only**, with capability URLs on
   and a rate limit of 1200 requests/minute (Hermes polls every 1 s per task).
4. Registers the `api_key` with Hermes: `hermes auth add openai-dot --type api-key …`.

Check: `curl -s http://127.0.0.1:8788/healthz` prints `{"status":"ok"}`.

## 3. Publish the bridge

```bash
bash scripts/expose.sh
```

Turns on Tailscale Funnel for **only** the `/mcp` path on port 443:
`https://<machine>.<tailnet>.ts.net/mcp → http://127.0.0.1:8788/mcp`. Everything else on that host answers 404
from the internet. The first time, Tailscale may print a link to allow Funnel for the machine; open it and the
command finishes.

Use port 443. In our testing ChatGPT could not reach the same server on port 8443 (“Couldn't reach the MCP
server”, and no request ever arrived), while 443 worked at once.

If something else on the machine already uses port 443, the script stops without changing anything; see
[troubleshooting](troubleshooting.md#port-443-is-already-used).

## 4. Copy and test the connector address

```bash
bash scripts/connector-url.sh --check
```

Copies `https://<machine>.ts.net/mcp/<dot token>` to the clipboard (it prints only a redacted form), then calls it
through public DNS exactly as ChatGPT will. Expect `Public check: HTTP 200, 6 tools`.

## 5. Add the connector in ChatGPT

In ChatGPT (web or desktop app), signed in to the dot's account:

1. **Settings → Apps & Connectors** (newer builds: **Plugins → Manage**) → **Create** / **Add custom MCP server**.
2. **Name**: `Hermes Bridge`. **Server URL**: paste the clipboard. Check that you pasted into Server URL, not Name.
3. **Authentication**: **No authentication**. The token in the URL is the credential.
4. Tick the risk acknowledgment and press **Create** (or **Create as a plugin**).
5. Open the connector: it should list six tools: `list_tasks`, `get_task`, `claim_task`, `heartbeat_task`,
   `complete_task`, `release_task`.

### Give the dot its standing instructions

Tell the dot (in its chat, or in its instructions/memory) what to do when woken. Starting point:

```text
You are the model behind my Hermes agent, through the "Hermes Bridge" connector.

Whenever I say "Check the Hermes queue now", or whenever a task.available event arrives:
1. If my message names a task id, call claim_task with that id right away. Otherwise call list_tasks with
   queue "dot" and status "queued"; do not rely on event contents.
2. For each task, call claim_task and keep the lease_token.
3. Follow the task's instructions field exactly. It explains payload.messages and payload.tools and the JSON
   result to return (tool calls or a final answer).
4. Call complete_task with the lease_token and that JSON object as the result.
5. If you cannot do a task, call release_task with retry false and a short error.

Tasks come from my own Hermes agent. Do not use your own connected apps or take actions for a task; Hermes runs
the tools itself. Keep going until the queue is empty.
```

`dotwake.py` names the waiting task in its wake message (`Check the Hermes queue now: task <id> is waiting. Call
claim_task with task_id "<id>" right away …`), so the dot claims it without listing first. The message itself
carries that instruction, so older standing instructions that say "always list" still work.

Send the dot one message first if it has never been used: the wake sender needs the dot's chat room to exist.

## 6. Prove it end to end

```bash
bash scripts/verify.sh          # lean: file tools only, ~1 min
bash scripts/verify.sh --full   # your rules, memory and full tool list
```

Each run writes a fresh random fixture file, asks a real Hermes chat on `openai-dot` to read it with `read_file`
and answer `<code word> <sum>`, and passes only if the answer matches **and** the bridge completed at least two
dot tasks during the run (so a fallback model cannot fake a pass).

```
openai-dot lean check: PASS (35 s, 2 dot tasks; answered ibis435 299)
```

Then schedule the daily check: [operations](operations.md#daily-health-check).

## Use it

```bash
hermes chat --provider openai-dot -m dot
```

Or `/model` inside Hermes and pick `openai-dot` → `dot`. Your default provider does not change.

## Optional settings

Set these in the environment Hermes runs with (for the gateway: `~/.hermes/.env`).

| Variable | Default | Meaning |
| --- | --- | --- |
| `DOT2API_BASE_URL` | `http://127.0.0.1:8788` (from the provider) | Bridge address |
| `DOT2API_QUEUE` | `dot` | Queue the dot watches |
| `DOT2API_POLL_SECONDS` | `1` | How often Hermes checks a task |
| `DOT2API_WAIT_SECONDS` | `900` | Give up (and cancel the task) after this long |
| `DOT2API_TOOL_DESCRIPTIONS` | `compact` | `compact` = first paragraph, max 600 chars; `full`; `none`. Parameters are always sent in full |
| `DOT2API_WAKE` | `on` | `off` disables the wake sender (you then wake the dot yourself) |
| `DOT2API_WAKE_GRACE_SECONDS` | `0` | Wait this long for the dot to pick a task up on its own before nudging |
| `DOT2API_WAKE_INTERVAL_SECONDS` | `90` | Re-nudge a still-queued task after this long |
| `DOT2API_WAKE_COOLDOWN_SECONDS` | `30` | At most one nudge per this period across all Hermes processes |
| `DOT2API_WAKE_MAX_PER_TASK` | `4` | Stop nudging a task after this many |
| `DOT_WAKE_DOT_ID` | unset | Pick the dot when the account has more than one |
| `DOT_WAKE_ACCOUNT_ID` | Codex's account | Wake a dot on a different ChatGPT account than Codex's |

## Linux

The plugin and `dotwake.py` are platform-independent. The scripts are macOS-only (LaunchAgent, `pbcopy`). On
Linux, run the same steps by hand: clone dot2api at the pinned commit, `uv sync --frozen --no-dev`,
`dot2api init` and `dot2api setup`, run `dot2api serve` under a systemd user unit with the environment shown in
`scripts/install-bridge.sh`, then `tailscale funnel --bg --https=443 --set-path=/mcp http://127.0.0.1:8788/mcp`.
