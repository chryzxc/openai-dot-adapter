#!/bin/bash
# Daily health check. Prints NOTHING when everything works, so a Hermes cron job with
# no_agent=true only messages you when something is wrong. Exit 1 on any problem.
#
# Checks: local bridge, token expiry (warns 7 days ahead), the public connector address,
# and a real end-to-end dot chat (scripts/verify.sh).
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
. "$here/lib.sh"

problems=()
bridge_up || problems+=("bridge not answering on $BRIDGE_URL (launchctl print gui/$(id -u)/$(service_label || echo '<label>'))")

expiring=$(sqlite3 "$BRIDGE_DB" "select principal || ' token expires ' || date(max(expires), 'unixepoch')
  from tokens where revoked = 0 group by principal
  having max(expires) < cast(strftime('%s', 'now', '+7 days') as integer)" 2>&1)
[ -z "$expiring" ] || problems+=("$(echo "$expiring" | tr '\n' ';') - run scripts/rotate-token.sh")

public=$(bash "$here/connector-url.sh" --check-only 2>&1 >/dev/null) || problems+=("public connector address: ${public:-failed}")

if [ ${#problems[@]} -eq 0 ]; then
  result=$(bash "$here/verify.sh" 2>&1) || problems+=("$result")
fi

[ ${#problems[@]} -eq 0 ] && exit 0
echo "openai-dot health check FAILED ($(date '+%Y-%m-%d %H:%M'))"
printf -- '- %s\n' "${problems[@]}"
echo "See docs/troubleshooting.md in the openai-dot-adapter repo."
exit 1
