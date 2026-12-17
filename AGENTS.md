# AGENTS.md

Guidance for AI agents working in this repository.

## What this is

A Hermes Agent provider plugin (`openai-dot`) that uses a ChatGPT dot as the model through a self-hosted
dot2api bridge. Read `README.md`, then `docs/architecture.md` before changing code.

## Rules

- Never print, log, commit or paste secrets: `~/.hermes/plugin-data/openai-dot/setup.json`, the connector
  address (`…/mcp/<token>`), `~/.codex/auth.json`, `~/.hermes/auth.json`, the bridge database. Scripts copy the
  connector address to the clipboard and print it redacted; keep it that way.
- Keep `openai-dot` optional. Never change the user's default Hermes provider.
- Plugin code (`__init__.py`, `dotclient.py`, `dotwake.py`) uses the Python standard library only.
- `dotwake.py` must keep its limits: one host, constant message template whose only variable is a task id matching `^task_[0-9a-f]{32}$`, no redirects, read-only credentials.
- Do not add tool calls, actions or messages the dot can trigger beyond the tools Hermes offers in a request.

## Checks

```bash
python3 -m unittest discover -s tests          # unit tests, standard library only
for f in scripts/*.sh; do bash -n "$f"; done   # script syntax (macOS bash 3.2 compatible)
bash scripts/install-plugin.sh && bash scripts/verify.sh   # real end-to-end check (needs the full setup)
git grep -nE 'd2a_[A-Za-z0-9]|/mcp/[A-Za-z0-9_-]{20,}'      # must print nothing
```

Scripts must run on macOS's bash 3.2: guard empty arrays with `${a[@]+"${a[@]}"}`, no `mapfile`, no `timeout`.

## Layout

See the table in `README.md`. Docs live in `docs/`; keep `docs/setup.md` and the scripts in sync.
