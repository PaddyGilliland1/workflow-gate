#!/usr/bin/env bash
# debug-warning.sh — Warns about debug statements in edited files
# PostToolUse hook — advisory only (always exit 0)
# Reads tool input from stdin JSON
set -euo pipefail

# Read stdin (hook input JSON)
INPUT=$(cat)

# Extract file path from tool_input
FILE_PATH=$(echo "$INPUT" | python3 -c "import json,sys; data=json.load(sys.stdin); print(data.get('tool_input',{}).get('file_path',''))" 2>/dev/null || echo "")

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
