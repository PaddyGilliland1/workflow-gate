#!/usr/bin/env bash
# debug-warning.sh — Warns about debug statements in edited files
set -euo pipefail

FILE_PATH="${1:-}"

if [[ -z "$FILE_PATH" ]] || [[ ! -f "$FILE_PATH" ]]; then
    exit 0
fi

EXTENSION="${FILE_PATH##*.}"

case "$EXTENSION" in
    py)
        if grep -nE '^\s*print\(' "$FILE_PATH" 2>/dev/null | head -3 >&2; then
            echo "WARNING: Python print() statements in $FILE_PATH — remove before commit." >&2
        fi
        ;;
    ts|tsx|js|jsx)
        if grep -nE '^\s*console\.(log|debug|warn|error)\(' "$FILE_PATH" 2>/dev/null | head -3 >&2; then
            echo "WARNING: console.log statements in $FILE_PATH — remove before commit." >&2
        fi
        ;;
    rs)
        if grep -nE '^\s*(println!|dbg!)\(' "$FILE_PATH" 2>/dev/null | head -3 >&2; then
            echo "WARNING: println!/dbg! statements in $FILE_PATH — remove before commit." >&2
        fi
        ;;
esac

exit 0
