#!/bin/bash
# Replace a bridge token and revoke the old one.
#
#   bash scripts/rotate-token.sh dot [days]   the connector token ChatGPT uses. Afterwards the
#                                             connector must get the new address (it is copied to
#                                             the clipboard); until then dot cannot reach the bridge.
#   bash scripts/rotate-token.sh api [days]   the key Hermes uses. Fully automatic.
#
# days defaults to 90 (dot2api allows 1 to 365). Tokens are never printed.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
. "$here/lib.sh"

which="${1:-}"; days="${2:-90}"
case "$which" in
  dot) field=dot_token ;;
  api) field=api_key ;;
  *) die "usage: rotate-token.sh dot|api [days]" ;;
esac
[ "$days" -ge 1 ] && [ "$days" -le 365 ] || die "days must be 1-365"

old="$(setup_value "$field")"
new="$(dot2api token-issue --principal "$which" --ttl $((days * 86400)))"
[ "${new#d2a_}" != "$new" ] || die "dot2api did not return a token"

# Save first, so a failure below never loses the new token.
python3 -I - "$SETUP_JSON" "$field" "$new" <<'EOF'
import json, os, sys
path, field, value = sys.argv[1:]
data = json.load(open(path))
data[field] = value
tmp = path + '.tmp'
fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, 'w') as f:
    json.dump(data, f)
os.replace(tmp, path)
EOF

if [ "$which" = api ]; then
  old_ids=$(hermes_dot_credential_ids)
  hermes auth add openai-dot --type api-key --label dot2api-local --api-key "$new" >/dev/null
  for id in $old_ids; do hermes auth remove openai-dot "$id" >/dev/null; done
  [ "$(hermes_dot_credential_ids | wc -l | tr -d ' ')" = 1 ] || die "expected exactly one openai-dot credential in Hermes; check: hermes auth list"
fi

fingerprint="$(printf '%s' "$old" | shasum -a 256 | cut -d' ' -f1)"
dot2api token-revoke --fingerprint "$fingerprint"
# token-revoke reports nothing either way; confirm the old token is really revoked.
[ "$(sqlite3 "$BRIDGE_DB" "select revoked from tokens where hash = '$fingerprint'")" = 1 ] \
  || die "the new token is saved, but the old one was not found to revoke; check: sqlite3 $BRIDGE_DB 'select principal, revoked from tokens'"
echo "Rotated the $which token (valid $days days); the old one is revoked."

if [ "$which" = dot ]; then
  bash "$here/connector-url.sh"
  echo "Paste it as the Server URL of a new ChatGPT connector (docs/setup.md, step 5), then delete the old connector."
fi
