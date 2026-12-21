# Security policy

## Report a vulnerability privately

Use [GitHub private vulnerability reporting](https://github.com/chryzxc/openai-dot-adapter/security/advisories/new). Please do not open a public issue or pull request for a suspected vulnerability. If you cannot use the form, open an issue asking for a private contact channel **without describing the problem**.

Include the affected commit or plugin version, operating system, integration (Dot Native, local API or legacy bridge), expected behavior and potential impact. Describe how to reproduce it using synthetic data. Never send credentials, connector URLs, room IDs, raw logs, databases, transcripts or screenshots containing personal data, even in a private report.

Security fixes target the latest `main` branch. Older snapshots have no separate maintenance branches. Please coordinate disclosure in the private advisory so users can update first.

## Before using the adapter

- **Dot Native and the local API:** Local sessions share a persistent upstream Dot room. Clearing local history does not erase messages there. Use one client at a time. Keep secrets out of prompts, images and tool output. Leave automatic sharing off for sensitive work.
- **Hermes Agent:** Keep tool permissions narrow. Review commands and file changes before allowing them. Dot review settings are separate from Hermes permissions.
- **Local API:** Keep the server on `127.0.0.1` on a trusted machine. Use a fresh key for each run. Never publish the port or put the key in a client configuration you plan to share.
- **Legacy bridge only:** The connector URL is a credential. See the [bridge security guide](docs/security.md) for exposure and rotation guidance.

If a secret was shared, stop the affected client and revoke or rotate the secret at its source. Removing a post or clearing a session does not invalidate a credential.
