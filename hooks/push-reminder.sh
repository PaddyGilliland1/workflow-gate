#!/usr/bin/env bash
# push-reminder.sh — Reminds to review changes before git push
set -euo pipefail

COMMAND="${TOOL_INPUT:-}"

if echo "$COMMAND" | grep -qE 'git\s+push'; then
    echo "REMINDER: Ensure all tests pass and /prebuild has been run before pushing." >&2
    STATE_FILE="${WFGATE_PROJECT_DIR:-.}/.workflow-gate-state.json"
    if [[ -f "$STATE_FILE" ]]; then
        CLOSEOUT=$(python3 -c "import json; print(json.load(open('$STATE_FILE')).get('closeout_pending', False))" 2>/dev/null || echo "False")
        if [[ "$CLOSEOUT" == "True" ]]; then
            echo "NOTE: Closeout is pending. Consider running /closeout after push." >&2
        fi
    fi
fi

exit 0
