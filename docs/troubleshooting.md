# Troubleshooting

Start with `bash scripts/verify.sh`; its FAIL line says how many dot tasks completed and what came back.

## Chat hangs, then fails after 15 minutes

The task stayed `queued`: the dot was not woken or did not claim it.

```bash
sqlite3 ~/.hermes/plugin-data/openai-dot/data/dot2api.sqlite3 \
  "select rowid, status, datetime(created,'unixepoch','localtime') from tasks order by rowid desc limit 5"
python3 ~/.hermes/plugins/openai-dot/dotwake.py     # prints "sent" or "failed: <reason>"
```

| `dotwake.py` says | Fix |
| --- | --- |
| `no unexpired ChatGPT login for the dot account` | Open the Codex app (or run `codex`) once so it refreshes its login |
| `ChatGPT login rejected (401)` | Same; if it persists, sign Codex out and in again |
| `expected one dot on the account, found 0` | Codex is signed in to a different account than the dot. Sign both into the same account, or set `DOT_WAKE_ACCOUNT_ID` |
| `found 2` (or more) | Set `DOT_WAKE_DOT_ID` to the dot you connected |
| `the dot has no chat room yet` | Send the dot one message in ChatGPT |
| `sent`, but the task stays queued | The dot cannot use the connector: open its chat and look at its reply (next section) |

## The dot says “Connection failed” or the connector is missing

- `bash scripts/connector-url.sh --check-only` must print `HTTP 200, 6 tools`. If not, see the next sections.
- The connector must use the **current** address. After a reboot the address stays the same; after
  `rotate-token.sh dot` it changes, and the connector must be recreated.
- The connector must be on the **same ChatGPT account** as the dot, and enabled for the dot.

## “Couldn't reach the MCP server” when creating the connector

- Use port 443 (`scripts/expose.sh`). In testing, port 8443 produced exactly this error and no request reached
  the Mac.
- `tailscale funnel status` must list `https://<host>/mcp` as **Funnel on**.
- Check from outside your network: `bash scripts/connector-url.sh --check-only`.

## Port 443 is already used

`expose.sh` refuses to replace another service on 443. Move it first, for example to 9119:

```bash
tailscale serve status --json > ~/serve-backup.json     # keep a copy
tailscale serve --https=443 off
tailscale serve --bg --https=9119 http://127.0.0.1:<that service's port>
bash scripts/expose.sh
```

That service is then at `https://<host>:9119/`.

## Public check fails but the bridge is up

| Symptom | Cause |
| --- | --- |
| `no public DNS record` | Funnel is off, or Tailscale is signed out |
| HTTP 404 | Funnel path is not `/mcp`, or the token in `setup.json` is not the one the bridge knows |
| HTTP 401/403 | token revoked or expired: `scripts/rotate-token.sh dot` |
| HTTP 429 | rate limit; the LaunchAgent should set `DOT2API_RATE_PER_MINUTE=1200` |

## `verify.sh` answers correctly but with fewer than 2 dot tasks

Hermes fell back to another model (for example after a 429 or 503 from the bridge). Check
`~/.hermes/logs/agent.log` for `fallback` and the bridge log for errors.

## Edited plugin files have no effect

Hermes runs provider plugins from a snapshot in `~/.hermes/runtime/provider-plugins/`. Install with
`bash scripts/install-plugin.sh` (it touches `~/.hermes/plugins` so a running gateway re-imports), and start a
new session; sessions already open keep the old code.

## `install-bridge.sh`: launchctl refused

Hermes blocks `launchctl` from inside its gateway. Run the script once from Terminal.app.

## Request too large (HTTP 413)

One message alone exceeds the ~120 KB budget (for example a huge pasted file). Split it, or have the agent read
the file in parts. Normal chats are trimmed automatically.

## Bridge will not start

```bash
tail -50 ~/.hermes/logs/openai-dot/dot2api.log
lsof -iTCP:8788 -sTCP:LISTEN          # something else on the port? set DOT2API_PORT and reinstall
```
