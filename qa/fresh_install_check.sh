#!/bin/bash
# Installs the release zip into an empty folder and checks that it starts, serves the page,
# works end to end and keeps its data across a restart. Prints a report.
#   qa/fresh_install_check.sh release/sudorank-v1.0.0-rc.1.zip
# Needs internet (the first run downloads the Python libraries). Uses port 8010.
set -u
ZIP=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
WORK=$(mktemp -d); trap 'kill $PID 2>/dev/null; rm -rf "$WORK"' EXIT
PORT=8010; URL=http://127.0.0.1:$PORT
FAILS=0
check() { if [ "$2" = "$3" ]; then echo "PASS | $1 | $3"; else echo "FAIL | $1 | expected $2, got $3"; FAILS=$((FAILS+1)); fi; }
wait_up() { for _ in $(seq 1 ${1:-90}); do curl -s -m1 -o /dev/null $URL/api/health && return 0; sleep 1; done; return 1; }
curl -s -m1 -o /dev/null $URL/api/health && { echo "Port $PORT is in use; not testing."; exit 2; }

cd "$WORK" && unzip -q "$ZIP" && cd sudorank-v* || exit 1
echo "Release: $(basename "$ZIP")  ($(du -h "$ZIP" | cut -f1) zip)"
echo "Starting with no venv, no database and no node_modules: $(ls | tr '\n' ' ')"
START=$(date +%s); PORT=$PORT ./start.sh > "$WORK/run1.log" 2>&1 & PID=$!
wait_up && echo "Ready after $(( $(date +%s) - START )) s on the first run"
check "health check" '{"status":"ok","database":"sqlite"}' "$(curl -s $URL/api/health)"
check "home page" 200 "$(curl -s -o "$WORK/index.html" -w '%{http_code}' $URL/)"
check "page asks nothing of other websites" 0 "$(grep -oE '(src|href)="https?://[^"]+' "$WORK/index.html" | wc -l | tr -d ' ')"
JS=$(grep -oE '/assets/index-[^"]+\.js' "$WORK/index.html"); check "script file" 200 "$(curl -s -o /dev/null -w '%{http_code}' $URL$JS)"
HEADERS=$(curl -sI $URL/)
for h in content-security-policy x-frame-options x-content-type-options referrer-policy; do
  check "header $h" 1 "$(echo "$HEADERS" | grep -ci "^$h:")"; done
check "sign up" 201 "$(curl -s -o /dev/null -w '%{http_code}' -X POST $URL/api/auth/register -H 'Content-Type: application/json' -d '{"username":"fresh_tester","password":"correct-horse-1"}')"
TOKEN=$(curl -s -X POST $URL/api/auth/login -d 'username=fresh_tester&password=correct-horse-1' | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
check "log in and fetch today's puzzle" 200 "$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $TOKEN" $URL/api/puzzle/daily)"
check "unknown API address" 404 "$(curl -s -o /dev/null -w '%{http_code}' $URL/api/nothing)"
check "database file created next to the app" 1 "$(ls backend/sudorank.db 2>/dev/null | wc -l | tr -d ' ')"
kill $PID; wait $PID 2>/dev/null
START=$(date +%s); PORT=$PORT ./start.sh > "$WORK/run2.log" 2>&1 & PID=$!
wait_up 60 && echo "Ready after $(( $(date +%s) - START )) s on the second run"
check "account still works after a restart" 200 "$(curl -s -o /dev/null -w '%{http_code}' -X POST $URL/api/auth/login -d 'username=fresh_tester&password=correct-horse-1')"
echo; [ $FAILS -eq 0 ] && echo "All checks passed." || echo "$FAILS check(s) failed."
exit $FAILS
