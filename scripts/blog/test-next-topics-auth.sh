#!/usr/bin/env bash
# Offline proof that a producer/auth failure is never reported as an empty topic queue.
# All producer, ingest, mail and alert paths are replaced inside a disposable copy of the wrapper.
set -uo pipefail
SOURCE="${1:-$(dirname "$0")/next-topics-refresh.sh}"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
pass=0 fail=0
ok() { pass=$((pass+1)); echo "  PASS: $1"; }
no() { fail=$((fail+1)); echo "  FAIL: $1"; }
mkdir -p "$T/bin" "$T/blog" "$T/home"
cp -f "$SOURCE" "$T/next-topics-refresh.sh"
cat > "$T/lib-cron-common.sh" <<'COMMON'
cron_fail() { echo "CRON_FAIL $*" >> "$NT_TEST_OUT/alerts"; }
liveness_markers() { echo "LIVENESS $1 rc=$2" >> "$NT_TEST_OUT/alerts"; }
COMMON
cat > "$T/nt.py" <<'PY'
import sys
cmd = sys.argv[1] if len(sys.argv) > 1 else ""
print({"ingest": "added 0", "validate": "queue ok", "list": "(top)"}.get(cmd, ""))
PY
cat > "$T/mail.cjs" <<'JS'
const a = process.argv; const i = a.indexOf("--subject");
require("fs").appendFileSync(process.env.NT_TEST_OUT + "/mail", a[i + 1] + "\n");
JS
# Fake producer: behaviour chosen by NT_MODE.
cat > "$T/bin/claude" <<'AGENT'
#!/usr/bin/env bash
case "$NT_MODE" in
  auth)    echo 'API Error: 401 {"type":"error","error":{"type":"authentication_error","message":"OAuth token has expired"}}'; exit 1 ;;
  crash)   echo "something broke"; exit 1 ;;
  empty)   echo "Umami shows no gaps this week; writing nothing."; exit 0 ;;
  partial) printf '{"topic":"a"}\n' > "$NT_STAGING"; echo "Please run /login"; exit 1 ;;
esac
AGENT
chmod +x "$T/bin/claude" "$T/next-topics-refresh.sh"

run() { # <mode> -> rc ; outputs in $T/out-<mode>
  local m="$1" o="$T/out-$1"; mkdir -p "$o"
  NT_MODE="$m" NT_TEST_OUT="$o" NT_STAGING="$T/blog/.next-topics.staging.jsonl" HOME="$T/home" \
    PATH="$T/bin:/usr/bin:/bin" CLAUDE_BIN="$T/bin/claude" NEXT_TOPICS_AGENT=claude \
    NEXT_TOPICS_LOG_DIR="$o/log" NEXT_TOPICS_BLOG_DIR="$T/blog" NEXT_TOPICS_PY="$T/nt.py" \
    NEXT_TOPICS_EMAIL_SCRIPT="$T/mail.cjs" NEXT_TOPICS_TIMEOUT=30 \
    bash "$T/next-topics-refresh.sh" >/dev/null 2>&1
}

check() { # <description> <condition...>: run the condition, record pass or fail
  local d="$1"; shift
  if "$@"; then ok "$d"; else no "$d"; fi
}
auth_ok()    { [ "$1" -ne 0 ] && grep -q "failed" "$T/out-auth/mail" && ! grep -q "queue refreshed" "$T/out-auth/mail" \
                 && grep -q "LIVENESS next-topics-refresh rc=2" "$T/out-auth/alerts"; }
crash_ok()   { [ "$1" -eq 2 ] && ! grep -q "queue refreshed" "$T/out-crash/mail"; }
empty_ok()   { [ "$1" -eq 0 ] && grep -q "no new candidates; producer OK" "$T/out-empty/mail"; }
partial_ok() { [ "$1" -eq 0 ] && grep -qi "producer error: .*please run /login" "$T/out-partial/mail"; }

run auth;    rc=$?; check "expired OAuth with nothing staged fails loudly, no 'refreshed' mail (rc=$rc)" auth_ok "$rc"
run crash;   rc=$?; check "producer crash with nothing staged fails (rc=$rc)" crash_ok "$rc"
run empty;   rc=$?; check "genuine empty run succeeds and says so (rc=$rc)" empty_ok "$rc"
run partial; rc=$?; check "failure after staging ingests and flags the error (rc=$rc)" partial_ok "$rc"

echo "next-topics-auth: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
