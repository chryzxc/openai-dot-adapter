# Legacy MCP bridge setup with an AI agent

For Dot Native or the local Chat Completions API, use the [AI setup prompts in the README](../README.md#ai-assisted-installation) instead.

An agent with a terminal (Hermes, Claude Code, Codex) can do almost all of the setup. Two steps stay with you:
allowing Tailscale Funnel in the browser (once per machine) and adding the connector in ChatGPT.

## The prompt

Paste this into the agent, in a session that can run shell commands on the Mac:

```text
Set up the openai-dot provider for Hermes from https://github.com/chryzxc/openai-dot-adapter.

1. Clone it to ~/Projects/openai-dot-adapter with gh (skip if it exists; otherwise git pull).
2. Read README.md, docs/setup.md and AGENTS.md before acting.
3. Check every prerequisite in docs/setup.md#prerequisites and report anything missing instead of guessing.
4. Run, in order, stopping at the first failure and fixing the cause:
   bash scripts/install-plugin.sh
   bash scripts/install-bridge.sh     (if launchctl is refused because you run inside Hermes, ask me to run
                                       this one command in Terminal.app, then continue)
   bash scripts/expose.sh             (if Tailscale prints an approval link, give it to me and wait)
   bash scripts/connector-url.sh --check
5. Then tell me to add the connector in ChatGPT (docs/setup.md step 5): the address is already on my clipboard.
   Do not print, log or paste the connector address or any token yourself.
6. When I say done, run bash scripts/verify.sh and then bash scripts/verify.sh --full, and report both lines.
7. Offer to schedule the daily health check (docs/operations.md#daily-health-check).

Rules: never print secrets from ~/.hermes/plugin-data/openai-dot/setup.json, ~/.codex/auth.json or
~/.hermes/auth.json; never change my default Hermes provider; never commit anything to the repo.
```

## What the agent will ask you for

| When | What you do |
| --- | --- |
| `install-bridge.sh` inside Hermes | Run that one command in Terminal.app (Hermes blocks `launchctl` from its gateway) |
| First `expose.sh` | Open the Tailscale link and allow Funnel for the machine |
| After `connector-url.sh` | Add the connector in ChatGPT with the clipboard address; paste the standing instructions to the dot |
| Optional | Approve the daily health-check cron job |

## Upgrading with an agent

```text
In ~/Projects/openai-dot-adapter: git pull, run python3 -m unittest discover -s tests, then
bash scripts/install-plugin.sh and bash scripts/verify.sh. Report the test count and the verify line.
```

## Rotating the connector token with an agent

```text
In ~/Projects/openai-dot-adapter run bash scripts/rotate-token.sh dot. Then tell me to replace the ChatGPT
connector's Server URL with my clipboard (create a new connector, delete the old one). When I say done, run
bash scripts/connector-url.sh --check-only and bash scripts/verify.sh.
```