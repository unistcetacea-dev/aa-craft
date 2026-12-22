#!/bin/sh
# Hands the event to guard.py with whichever Python 3 this computer has. Without one it lets everything through:
# aa_tool.py needs Python too, so there is no canvas to guard yet. `{}` means "nothing to say" to both programs.
here=$(dirname "$0")
event=$(cat)
case "$event" in
  *'"Stop"'* | *.json*) ;;
  *) echo "{}"; exit 0 ;;
esac
for python in python3 python py; do
  if "$python" -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
    printf '%s' "$event" | "$python" -X utf8 "$here/guard.py"
    exit 0
  fi
done
echo "{}"
