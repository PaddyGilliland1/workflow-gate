#!/usr/bin/env bash
# record-commit.sh — Post-commit hook to reset pre-commit gate
set -euo pipefail

STATE_FILE="${WFGATE_PROJECT_DIR:-.}/.workflow-gate-state.json"

if [[ ! -f "$STATE_FILE" ]]; then
    exit 0
fi

COMMIT_HASH=$(git rev-parse HEAD 2>/dev/null || echo "unknown")

python3 -c "
import json
from datetime import datetime
from pathlib import Path

state_path = Path('$STATE_FILE')
state = json.loads(state_path.read_text())

state.setdefault('commits', []).append({
    'hash': '$COMMIT_HASH',
    'timestamp': datetime.now().isoformat(),
})

pre_commit = state.get('gates', {}).get('pre_commit', {})
for step in pre_commit.get('steps', {}).values():
    step['status'] = 'pending'
    step['completed_at'] = None
    step['evidence'] = None

state['closeout_pending'] = True
state_path.write_text(json.dumps(state, indent=2))
print(f'Commit ${COMMIT_HASH:0:8} recorded. Pre-commit gate reset. Closeout pending.')
"
