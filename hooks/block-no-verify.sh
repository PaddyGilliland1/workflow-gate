#!/usr/bin/env bash
# block-no-verify.sh — Blocks --no-verify flag on git commits
# Exit 0 = allow, Exit 2 = block
# Reads tool input from stdin JSON
set -euo pipefail

# Read stdin (hook input JSON)
INPUT=$(cat)

# Extract the command from tool_input
COMMAND=$(echo "$INPUT" | python3 -c "import json,sys; data=json.load(sys.stdin); print(data.get('tool_input',{}).get('command',''))" 2>/dev/null || echo "")

if echo "$COMMAND" | grep -qE '\-\-no-verify'; then
    echo "BLOCKED: --no-verify is not allowed. Pre-commit hooks must run." >&2
    echo "If hooks are failing, fix the underlying issue." >&2
    exit 2
fi

exit 0
