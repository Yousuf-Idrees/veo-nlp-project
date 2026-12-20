#!/usr/bin/env bash
# PostToolUse: format/lint the edited file. Errors go to stderr (exit 2) so Claude fixes them.
f=$(python3 -c 'import json,sys; print((json.load(sys.stdin).get("tool_input") or {}).get("file_path",""))')
[ -z "$f" ] || [ ! -f "$f" ] && exit 0

case "$f" in
  *.py)
    command -v ruff >/dev/null || exit 0
    ruff format "$f" >/dev/null 2>&1
    out=$(ruff check "$f" 2>&1) || { echo "$out" >&2; exit 2; }
    ;;
  *.ts|*.tsx)
    dir=$(dirname "$f"); root="$dir"
    while [ "$root" != "/" ] && [ ! -f "$root/package.json" ]; do root=$(dirname "$root"); done
    [ -f "$root/package.json" ] || exit 0
    (cd "$root" && npx --no-install prettier --write "$f" >/dev/null 2>&1)
    ;;
  */docs/hardware.md)
    if grep -qiE "confirmed" "$f" && ! grep -qiE "assumption" "$f"; then
      echo "hardware.md claims 'confirmed' but has no Assumptions section. Separate confirmed facts from assumptions." >&2
      exit 2
    fi
    ;;
esac
exit 0
