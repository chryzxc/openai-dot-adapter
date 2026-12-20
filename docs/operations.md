# Operations

## Daily health check

`scripts/health-check.sh` prints **nothing** when everything works and a short report otherwise. It checks:

1. the local bridge answers `/healthz`;
2. no active token expires within 7 days;
3. the public connector address answers `tools/list` through public DNS (clipboard untouched);
4. a real lean dot chat passes (`scripts/verify.sh`).

Schedule it as a script-only Hermes cron job, so no model runs unless there is a problem to report. The wrapper
in `~/.hermes/scripts/` is needed because Hermes cron scripts must live there:

```bash
cat > ~/.hermes/scripts/openai-dot-health.sh <<'EOF'
#!/bin/bash
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
repo="${OPENAI_DOT_REPO:-$HOME/Projects/openai-dot-adapter}"
[ -f "$repo/scripts/health-check.sh" ] || { echo "openai-dot health check FAILED: repo not found at $repo"; exit 0; }
bash "$repo/scripts/health-check.sh" 2>&1
exit 0
EOF
chmod +x ~/.hermes/scripts/openai-dot-health.sh
```

Then ask Hermes: *“Create a script-only cron job named ‘openai-dot daily health check’ that runs
openai-dot-health.sh every day at 9am, no agent, catch up if missed.”* The wrapper exits 0 on failure on purpose:
the scheduler then delivers the printed report as a message, instead of only recording a script error.

A full health check takes about a minute and costs two dot tasks.

## Tokens

| Token | Used by | Rotate | After rotating |
| --- | --- | --- | --- |
| `api` | Hermes → bridge | `bash scripts/rotate-token.sh api [days]` | nothing; Hermes's credential is replaced automatically |
| `dot` | ChatGPT connector → bridge | `bash scripts/rotate-token.sh dot [days]` | create a new connector with the clipboard address, delete the old one |

Both scripts save the new token before revoking the old one and confirm the revocation in the database. Until
you update the connector after a `dot` rotation, the dot cannot reach the bridge and chats wait until they time
out.

Rotate the `dot` token whenever the connector address may have been seen by someone else (pasted in a chat,
shown in a screenshot, logged).

Check expiry:

```bash
sqlite3 ~/.hermes/plugin-data/openai-dot/data/dot2api.sqlite3 \
  "select principal, revoked, date(expires,'unixepoch') from tokens"
```

## Service control

```bash
label=$(bash -c '. scripts/lib.sh; service_label')
launchctl print gui/$(id -u)/$label | grep -E 'state|pid'
launchctl kickstart -k gui/$(id -u)/$label      # restart
tail -f ~/.hermes/logs/openai-dot/dot2api.log
```

## Inspecting the queue

```bash
db=~/.hermes/plugin-data/openai-dot/data/dot2api.sqlite3
sqlite3 $db "select status, count(*) from tasks group by status"
sqlite3 $db "select rowid, datetime(created,'unixepoch','localtime'), status, length(payload) from tasks order by rowid desc limit 10"
```

`length(payload)` shows how close a request was to the 128 KiB limit.

## Concurrency

```bash
bash scripts/concurrency-test.sh 2
```

Runs N chats at once, each with its own fixture, and fails if any chat gets another chat's answer. Measured:
two chats, both correct, 57 s, 4 tasks. The dot works through the queue one task at a time, so wall time grows
with the number of parallel chats.

## Backups

```bash
DOT2API_DATA_DIR=~/.hermes/plugin-data/openai-dot/data \
  ~/.hermes/plugin-data/openai-dot/dot2api/.venv/bin/dot2api backup --output /path/to/backup.sqlite3
```

Treat backups as sensitive: they contain full conversations.

## Upgrading

- **Plugin:** `git pull && python3 -m unittest discover -s tests && bash scripts/install-plugin.sh && bash scripts/verify.sh`.
- **Bridge:** review the upstream diff, change `DOT2API_REF` in `scripts/lib.sh`, rerun
  `scripts/install-bridge.sh`, restart the service, run `scripts/verify.sh`.
