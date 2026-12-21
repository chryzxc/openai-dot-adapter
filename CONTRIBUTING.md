# Contributing to OpenAI Dot Adapter

For a bug, start with a small example using invented data. For a new feature, describe the workflow in an issue before making a large change. For security concerns, [report privately](SECURITY.md). Follow the [code of conduct](CODE_OF_CONDUCT.md).

## Work locally

Fork the repository, clone your fork and create a branch from the latest `main`. Run these checks from the repository root with Python 3.9+ and Bash. They do not require a live Dot account.

```bash
python3 -m unittest discover -s tests
for f in scripts/*.sh; do bash -n "$f" || exit 1; done
git diff --check
```

Add a regression test for a bug. Use fake responses and temporary files, never a real conversation or credentials. Keep scripts compatible with macOS Bash 3.2.

| Area | What to check |
| --- | --- |
| Dot Native (`native/`, `dotagent.py`, `dotnative.py`) | With the changed plugin installed in a test Hermes profile, run `bash scripts/verify-native.sh`. The checks do not prove a live Dot exchange. |
| Local API (`adapter.py`, `protocols.py`, `sessions.py`) | Cover request and response formats, session boundaries and errors. Optional: `python3 checks/client_compat.py sdk` with both SDKs installed uses simulated Dot replies. |
| Legacy bridge (`dotclient.py`, `dotwake.py`) | Keep the fixed wake destination, task ID validation and no-redirect rule. Do not expose a bridge just to run unit tests. |

## Open a pull request

Keep the change focused. Preserve the user's default provider, standard-library runtime and existing permission checks. Only request tools the client offered. Update the setup instructions if behavior changes.

Explain what changed, list the checks you ran and distinguish simulated replies from live tests. Mention anything you could not verify. Review the diff for private information before pushing. Submit only work you have the right to share under the [MIT license](LICENSE).
