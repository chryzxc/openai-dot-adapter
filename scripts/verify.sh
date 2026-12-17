#!/bin/bash
# End-to-end check: a real Hermes chat on openai-dot must read a local file through a Hermes tool
# and answer with its contents. Exit 0 on PASS.
#
#   bash scripts/verify.sh          lean chat: file tools only, no rules or memory (~1 min)
#   bash scripts/verify.sh --full   a normal chat: your rules, memory and full tool list
#
# A fallback model could also answer correctly, so PASS also needs at least two dot tasks
# (tool call, then answer) completed by the bridge during the run.
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

mode="lean"; args=(--ignore-rules -t file)
if [ "${1:-}" = "--full" ]; then mode="full"; args=(); fi

dir="$DOT_ROOT/verify"
mkdir -p "$dir"
read -r word total < <(python3 -I - "$dir/fixture.txt" <<'EOF'
import random, sys
word = random.choice(['otter', 'lynx', 'marten', 'ibis', 'gecko', 'heron', 'okapi']) + str(random.randint(100, 999))
nums = [random.randint(10, 99) for _ in range(5)]
with open(sys.argv[1], 'w') as f:
    f.write(f"Fixture for the openai-dot end-to-end check.\nCODE_WORD: {word}\nNUMBERS: {', '.join(map(str, nums))}\n")
print(word, sum(nums))
EOF
)
expected="$word $total"

start=$(date +%s)
answer=$(cd "$dir" && hermes chat --oneshot -Q ${args[@]+"${args[@]}"} --provider openai-dot -m dot --max-turns 6 \
  -q "Use read_file on $dir/fixture.txt. Reply with only: <CODE_WORD> <sum of NUMBERS>" 2>/dev/null | head -1)
secs=$(( $(date +%s) - start ))
tasks=$(sqlite3 "$BRIDGE_DB" "select count(*) from tasks where status='completed' and created >= $start" 2>/dev/null)

if [ "$answer" = "$expected" ] && [ "${tasks:-0}" -ge 2 ]; then
  echo "openai-dot $mode check: PASS ($secs s, $tasks dot tasks; answered $answer)"
  exit 0
fi
echo "openai-dot $mode check: FAIL ($secs s, ${tasks:-0} dot tasks completed; answered '${answer:-<nothing>}', expected '$expected')"
exit 1
