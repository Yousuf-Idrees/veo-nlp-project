#!/usr/bin/env bash
# Stop hook: block "done" if tests/builds that exist are failing.
active=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("stop_hook_active",False))')
[ "$active" = "True" ] && exit 0

root="${CLAUDE_PROJECT_DIR:-.}"
fail=""

if [ -d "$root/backend/app/tests" ] && command -v pytest >/dev/null; then
  (cd "$root/backend" && pytest -q 2>&1 | tail -15) || fail="$fail backend-tests"
fi
if [ -f "$root/frontend/package.json" ] && [ -d "$root/frontend/node_modules" ]; then
  (cd "$root/frontend" && npm run build --silent 2>&1 | tail -15) || fail="$fail frontend-build"
fi
if [ -f "$root/firmware/platformio.ini" ] && command -v pio >/dev/null; then
  (cd "$root/firmware" && pio run 2>&1 | tail -15) || fail="$fail firmware-build"
fi

if [ -n "$fail" ]; then
  echo "Not done. Failing:$fail. Fix before finishing." >&2
  exit 2
fi
exit 0
