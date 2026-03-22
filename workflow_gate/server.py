"""Workflow Gate MCP Server — enforces development workflow via gates."""
from __future__ import annotations

import json
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .config_loader import load_config
from .models import GateId
from .state_manager import StateManager

# Resolve paths from environment or defaults
PROJECT_DIR = Path(os.environ.get("WFGATE_PROJECT_DIR", "."))
CONFIG_PATH = PROJECT_DIR / os.environ.get(
    "WFGATE_CONFIG", "workflow-steps.json"
)
STATE_PATH = PROJECT_DIR / os.environ.get(
    "WFGATE_STATE", ".workflow-gate-state.json"
)
ARCHIVE_PATH = PROJECT_DIR / os.environ.get(
    "WFGATE_ARCHIVE", ".workflow-gate-archive.jsonl"
)

config = load_config(CONFIG_PATH)
manager = StateManager(STATE_PATH, ARCHIVE_PATH, config)

mcp = FastMCP(
    "workflow-gate",
    instructions=(
        "Enforces development workflow gates: "
        "pre-code, pre-commit, post-commit"
    ),
)


@mcp.tool()
def complete_step(step_id: str, evidence: str | None = None) -> str:
    """Mark a workflow step as complete.

    Args:
        step_id: The step identifier (e.g., "configs_read", "tests_passed")
        evidence: Optional evidence string (e.g., "pytest: 1230 passed")
    """
    result = manager.complete_step(step_id, evidence)
    return json.dumps(result, indent=2)


@mcp.tool()
def check_gate(gate_id: str) -> str:
    """Check if a workflow gate is open or locked.

    Args:
        gate_id: One of "pre_code", "pre_commit", "post_commit"
    """
    try:
        gid = GateId(gate_id)
    except ValueError:
        return json.dumps(
            {
                "error": (
                    f"Unknown gate: {gate_id}. "
                    "Use: pre_code, pre_commit, post_commit"
                )
            }
        )
    result = manager.check_gate(gid)
    return json.dumps(result, indent=2)


@mcp.tool()
def override_gate(gate_id: str, reason: str) -> str:
    """Emergency bypass of a gate with mandatory justification.

    Minimum 10 characters, logged permanently to audit trail.

    Args:
        gate_id: One of "pre_code", "pre_commit", "post_commit"
        reason: Why the override is needed (minimum 10 characters)
    """
    try:
        gid = GateId(gate_id)
    except ValueError:
        return json.dumps({"error": f"Unknown gate: {gate_id}"})
    result = manager.override_gate(gid, reason)
    return json.dumps(result, indent=2)


@mcp.tool()
def record_commit(commit_hash: str, ado_id: str | None = None) -> str:
    """Record a successful git commit. Resets pre-commit gate for next cycle.

    Args:
        commit_hash: The git commit hash
        ado_id: The ADO work item ID (e.g., "ADO-30897")
    """
    result = manager.record_commit(commit_hash, ado_id)
    return json.dumps(result, indent=2)


@mcp.tool()
def status() -> str:
    """Get full workflow gate status for the current session."""
    result = manager.status()
    return json.dumps(result, indent=2)


@mcp.tool()
def reset_session() -> str:
    """Archive current session and start a fresh one.

    Use at session start or after closeout.
    """
    result = manager.reset()
    return json.dumps(result, indent=2)
