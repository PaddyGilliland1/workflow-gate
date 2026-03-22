#!/usr/bin/env bash
# block-no-verify.sh — Blocks --no-verify flag on git commits
set -euo pipefail

COMMAND="${TOOL_INPUT:-}"

if echo "$COMMAND" | grep -qE '\-\-no-verify'; then
    echo "BLOCKED: --no-verify is not allowed. Pre-commit hooks must run." >&2
    echo "If hooks are failing, fix the underlying issue." >&2
    exit 1
fi

exit 0
