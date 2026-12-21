# Agent sessions implementation plan

Goal: keep client tasks distinct at the local HTTP boundary without assuming separate upstream rooms. Use only the standard library and the existing serial server. Do not change authentication, native defaults, tool permissions or transport.

1. In tests/test_protocols.py exercise the HTTP boundary with a fixture transport. Demonstrate missing session separation, reset, expiry, budget enforcement and repeat-result rejection before editing production code.
2. Add sessions.py and connect it in adapter.py after protocol normalization. Use bounded in-memory state with idle expiry. Bind each issued call to the session, ID, name and JSON arguments. Consume it once before delivery, limit chains, and keep result review and client execution intact. Support authenticated reset.
3. In dotnative.py apply optional context after text preparation to avoid reinterpreting old text as files. Retain only completed plain text pairs. Drop whole older pairs before rejecting an oversized current prompt. No client transcript replay, image caching or tool output history.
4. Test named and anonymous requests, multi-step calls, authentication and the unchanged native path. Run python3 -m unittest discover -s tests, checks/client_compat.py with OpenCode and both SDKs, and git diff --check. Document the limits in README.md. Push only after checks pass and compare the private remote head to the local commit.

Upstream isolation requires independently addressable conversations. A local session label cannot provide that or make a shared room safe for unrelated tenants.
