#!/usr/bin/env bash
# check-gate.sh — Fast gate check (reads JSON, no MCP calls)
# Usage: check-gate.sh <gate_id>
# Exit 0 = gate open, Exit 1 = gate locked
set -euo pipefail

GATE_ID="${1:?Usage: check-gate.sh <gate_id>}"
STATE_FILE="${WFGATE_PROJECT_DIR:-.}/.workflow-gate-state.json"

if [[ ! -f "$STATE_FILE" ]]; then
    if [[ "$GATE_ID" == "pre_code" ]]; then
        echo "Workflow gate: No session started. Run /session-init first." >&2
        exit 1
    fi
    exit 0
fi

python3 -c "
import json, sys

with open('$STATE_FILE') as f:
    state = json.load(f)

gate = state.get('gates', {}).get('$GATE_ID', {})
steps = gate.get('steps', {})

missing = [
    sid for sid, s in steps.items()
    if s.get('status') == 'pending'
]

if missing:
    print(f'Workflow gate [$GATE_ID] LOCKED. Missing: {chr(44).join(missing)}', file=sys.stderr)
    print('Complete these steps or use override_gate() with justification.', file=sys.stderr)
    sys.exit(1)

sys.exit(0)
"
