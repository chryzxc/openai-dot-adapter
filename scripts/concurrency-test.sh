#!/bin/bash
# Run N openai-dot chats at the same time (default 2), each reading its own fixture file, and check
# that every chat gets ITS OWN answer back. Exit 0 when all pass.
#
#   bash scripts/concurrency-test.sh [N]
#
# This catches crossed replies (chat A receiving chat B's result) and wake/claim races between
# chats that share one dot.
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/lib.sh"

n="${1:-2}"
dir="$DOT_ROOT/verify/concurrency"
mkdir -p "$dir"
rm -f "$dir"/*.txt "$dir"/*.out

for i in $(seq 1 "$n"); do
  python3 -I - "$dir/fixture$i.txt" "$i" > "$dir/expected$i.out" <<'EOF'
import random, sys
word = random.choice(['otter', 'lynx', 'marten', 'ibis', 'gecko', 'heron', 'okapi']) + str(random.randint(100, 999))
nums = [random.randint(10, 99) for _ in range(5)]
with open(sys.argv[1], 'w') as f:
    f.write(f"Fixture {sys.argv[2]} for the openai-dot concurrency check.\nCODE_WORD: {word}\nNUMBERS: {', '.join(map(str, nums))}\n")
print(word, sum(nums))
EOF
done

start=$(date +%s)
for i in $(seq 1 "$n"); do
  (cd "$dir" && hermes chat --oneshot -Q --ignore-rules -t file --provider openai-dot -m dot --max-turns 6 \
    -q "Use read_file on $dir/fixture$i.txt. Reply with only: <CODE_WORD> <sum of NUMBERS>" \
    2>/dev/null | head -1 > "$dir/answer$i.out"; echo $(( $(date +%s) - start )) > "$dir/secs$i.out") &
done
wait
secs=$(( $(date +%s) - start ))
tasks=$(sqlite3 "$BRIDGE_DB" "select count(*) from tasks where status='completed' and created >= $start")

fail=0
for i in $(seq 1 "$n"); do
  want="$(cat "$dir/expected$i.out")"; got="$(cat "$dir/answer$i.out")"
  if [ "$got" = "$want" ]; then echo "chat $i: PASS after $(cat "$dir/secs$i.out") s ($got)"
  else echo "chat $i: FAIL after $(cat "$dir/secs$i.out") s (got '${got:-<nothing>}', expected '$want')"; fail=1; fi
done
echo "$n chats in $secs s; $tasks dot tasks completed (at least $((n * 2)) expected)"
[ "$fail" = 0 ] && [ "$tasks" -ge $((n * 2)) ]
