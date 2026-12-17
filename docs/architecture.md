# Architecture

## Components

| Component | Where | Role |
| --- | --- | --- |
| Provider plugin (`__init__.py`, `plugin.yaml`) | `~/.hermes/plugins/openai-dot/` | Registers provider `openai-dot`, model `dot`, 64K context, base URL `http://127.0.0.1:8788` |
| `dotclient.py` | same | OpenAI-style chat request ⇄ dot2api task; polling; trimming; result parsing; wake scheduling |
| `dotwake.py` | same | Sends one wake message (naming the task) to the dot's ChatGPT chat |
| dot2api bridge | `~/.hermes/plugin-data/openai-dot/dot2api`, LaunchAgent | Task queue (SQLite), REST API for Hermes, MCP server for the dot |
| Tailscale Funnel | Tailscale | Public HTTPS on port 443, path `/mcp` only, forwarded to the bridge |
| ChatGPT connector | ChatGPT account | Gives the dot six task tools at the secret capability address |

## One model turn

1. Hermes calls the provider with `messages` and `tools` (OpenAI chat-completions shape).
2. `to_dot_messages` converts roles (`developer` → `system`), tool calls and tool results; image or audio
   parts become a text note (`[image_url omitted: the dot receives text only]`).
3. `to_dot_tools` sends each tool's name, parameters and description. By default the description is
   **compact** (first paragraph, at most 600 characters); `DOT2API_TOOL_DESCRIPTIONS=full|none` changes that.
4. `fit` makes the request fit the bridge's 128 KiB body limit (budget 120,000 bytes including the fixed
   instructions), in this order:
   1. cap each long tool output;
   2. drop the oldest turns, always keeping system messages and the latest message, and never starting on a
      tool result whose call was dropped;
   3. if one message alone is still too large, fail with HTTP 413 rather than send a broken conversation.
5. `POST /v1/tasks` creates a task on queue `dot` with fixed `instructions` (the JSON protocol below) and the
   payload.
6. The plugin asks the `Waker` to nudge the dot (see below) as soon as the task is queued; the wake is
   sent from a background thread so polling never waits on it. It polls `GET /v1/tasks/<id>` every 1 s.
   After 900 s it cancels the task and fails the turn.
7. The dot claims the task over MCP, reads `instructions` and `payload`, and completes it with JSON.
8. `parse_result` accepts the result as an object or as text (also inside a ```json fence):
   - `{"tool_calls": [{"name": "...", "arguments": {...}}], "content": "..."}` → Hermes tool calls;
   - `{"content": "..."}` → final answer;
   - a tool name not in the request becomes plain text (`unknown tool 'x'`), so the dot cannot invoke tools
     Hermes did not offer.
9. Hermes runs the tools locally and starts the next turn with their results.

## Waking the dot

dot2api supports MCP events (`task.available`), and ChatGPT does subscribe, but in testing the dot handled one
alert, then unsubscribed while tasks stayed queued. So the plugin wakes it directly:

- `Waker.nudge(task_id)` calls `dotwake.wake(task_id)`, which posts a message naming that task:
  `Check the Hermes queue now: task <id> is waiting. Call claim_task with task_id "<id>" right away …`.
  The id must match `^task_[0-9a-f]{32}$`; anything else falls back to the constant
  `Check the Hermes queue now and process every queued task.`
- Naming the task matters for speed: bridge `list_tasks` returns every task's full payload (~100 KB for a normal
  chat), so a dot that lists first reads the request twice and makes an extra round trip. Measured: the dot
  claimed a task 18 s after submission when it listed first, 7–8 s when told the id.
- One nudge makes the dot drain the whole queue, so nudges are rate-limited **across all Hermes processes**
  with a shared timestamp file (`plugin-data/openai-dot/wake.last`, cooldown 30 s), re-sent per task at most
  every 90 s, at most 4 times.
- Failures never break the chat: `nudge()` returns `failed: <reason>` and the task keeps waiting.

`dotwake.py` finds credentials by reading (never writing) `~/.codex/auth.json` and Hermes's own `openai-codex`
credential pool, using the freshest unexpired token for the Codex account. It looks up the dot's chat room once
(`GET /backend-api/tbo`) and caches `{account, room}` in `plugin-data/openai-dot/wake-room.json` (mode 600).

## Hermes loading detail

Hermes imports provider plugins from a snapshot under `~/.hermes/runtime/provider-plugins/`, not directly from
`~/.hermes/plugins/openai-dot/`. A running gateway re-imports when the `~/.hermes/plugins` directory's mtime
changes (it watches for added plugins, not for edits inside one). `scripts/install-plugin.sh` touches that
directory for this reason; without it, edited files are ignored until the gateway restarts.

## Files and state

| Path | Contents | Sensitive |
| --- | --- | --- |
| `~/.hermes/plugin-data/openai-dot/setup.json` | `api_key`, `dot_token`, queue | yes, mode 600 |
| `…/data/dot2api.sqlite3` | tasks (full conversations), tokens (SHA-256 hashes), audit, subscriptions | yes, dir mode 700 |
| `…/data/encryption.key` | bridge encryption key | yes |
| `…/wake.last`, `…/wake-room.json` | last nudge time; account and room id | low |
| `…/verify/` | test fixtures | no |
| `~/Library/LaunchAgents/<label>.plist` | how the bridge runs (no secrets) | no |
| `~/.hermes/logs/openai-dot/dot2api.log` | bridge log | may contain request paths |
