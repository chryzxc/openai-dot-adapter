# Legacy bridge security

For Dot Native, the local API or private vulnerability reports, see the [repository security policy](../SECURITY.md). The exposure details below apply only to the optional bridge.

## Exposure

| Surface | Reachable from | Protection |
| --- | --- | --- |
| Bridge REST API (`/v1/…`) | this Mac only (`127.0.0.1:8788`) | bearer `api_key` |
| Bridge MCP (`/mcp/<dot_token>`) | the internet, via Tailscale Funnel | the secret token in the path (capability URL) |
| Everything else on the Funnel host | the internet | 404; only `/mcp` is published |

The connector address **is** the credential. Anyone who has it can read queued conversations (which include
your Hermes system prompt, memory and tool outputs) and answer them, including with tool calls that Hermes would
run on your machine. Treat it like a password; rotate it with `scripts/rotate-token.sh dot` if it leaks.

Mitigations in place: tokens expire (90 days by default) and are stored hashed in the bridge; results may only
call tools Hermes offered in that request; Hermes's own approval rules still apply to dangerous tool calls.

## What the dot sees

Every request carries the conversation as Hermes built it: system prompt, rules files, memory, earlier turns
and tool outputs. Use `--ignore-rules` and a small toolset (`-t file`) for work where that matters, and avoid
pointing `openai-dot` chats at secrets.

## `dotwake.py` review (December 2026)

| Property | How it is enforced |
| --- | --- |
| Talks to one host | `HOST = 'https://chatgpt.com'` is a constant; no URL is built from input |
| TLS verified | `ssl.create_default_context()` (certificate and hostname checks) |
| Token never re-sent elsewhere | redirects raise `WakeError`; `Authorization` and account headers are added unredirected |
| Two calls only | `GET /backend-api/tbo`, `POST /backend-api/messaging/rooms/<room>/messages` |
| Fixed message | the body is the constant `WAKE_TEXT` or the constant `TASK_TEXT` with one task id; the id must match `^task_[0-9a-f]{32}$` or the constant is sent (tested with injection-style ids) |
| No path injection | room ids (from the API or the cache file) must match `^[A-Za-z0-9][A-Za-z0-9._~-]{0,199}$` |
| Read-only credentials | login files are read, never written or refreshed; tokens within 2 minutes of expiry are skipped |
| Right account only | only tokens whose JWT account claim equals the Codex account (or `DOT_WAKE_ACCOUNT_ID`) are used |
| Bounded I/O | 20 s timeout, responses capped at 1 MB |
| No secret leakage | error messages contain HTTP status and endpoint name only; tests assert the token is absent |

Residual risks:

- It uses ChatGPT's **private web backend**, which is undocumented. OpenAI may change it or consider such use
  against its terms. If it breaks, chats wait in `queued` and the health check reports it; set
  `DOT2API_WAKE=off` to stop using it.
- It relies on your existing Codex login. Anything that can read `~/.codex/auth.json` can already act as you;
  this module does not widen that.
- It is not a clean-room implementation: it was written after reading how the `chatgpt-dot-cli` project sends
  messages, then reimplemented with the standard library only.

## The bridge

dot2api is third-party code (MIT). `scripts/install-bridge.sh` installs the reviewed commit
`66a761505ff73c5dca730260efcaeb5697db81ad` with locked dependencies (`uv sync --frozen`) and binds it to
`127.0.0.1`. Review the diff before changing `DOT2API_REF`.

## Repository hygiene

The repository must never contain tokens, connector addresses, `setup.json`, the database, logs or `auth.json`
files. `.gitignore` blocks the obvious names; check with
`git grep -nE 'd2a_[A-Za-z0-9]|/mcp/[A-Za-z0-9_-]{20,}'` before pushing (it should print nothing).
