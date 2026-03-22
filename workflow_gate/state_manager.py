"""State file management — read, write, archive, reset."""
from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path

from .models import (
    GateId,
    GateState,
    OverrideRecord,
    SessionState,
    StepRecord,
    StepStatus,
    WorkflowConfig,
)


class StateManager:
    """Manages the workflow gate state file and archive."""

    def __init__(
        self, state_path: Path, archive_path: Path, config: WorkflowConfig
    ):
        self.state_path = state_path
        self.archive_path = archive_path
        self.config = config
        self._state: SessionState | None = None

    @property
    def state(self) -> SessionState:
        if self._state is None:
            self._state = self._load_or_create()
        return self._state

    def _load_or_create(self) -> SessionState:
        """Load existing state or create new session."""
        if self.state_path.exists():
            data = json.loads(self.state_path.read_text())
            return SessionState.model_validate(data)
        return self._new_session()

    def _new_session(self) -> SessionState:
        """Create a fresh session with all steps from config."""
        session = SessionState(
            session_id=str(uuid.uuid4())[:8],
            project=self.config.project,
        )
        for gate_def in self.config.gates:
            gate = GateState(gate_id=gate_def.gate_id)
            for step_def in gate_def.steps:
                gate.steps[step_def.step_id] = StepRecord(
                    step_id=step_def.step_id
                )
            session.gates[gate_def.gate_id] = gate
        return session

    def save(self) -> None:
        """Write current state to file."""
        self.state_path.write_text(self.state.model_dump_json(indent=2))

    def complete_step(
        self, step_id: str, evidence: str | None = None
    ) -> dict:
        """Mark a step as complete."""
        for gate in self.state.gates.values():
            if step_id in gate.steps:
                step = gate.steps[step_id]
                step.status = StepStatus.COMPLETE
                step.completed_at = datetime.now()
                step.evidence = evidence
                self.save()
                return {
                    "step_id": step_id,
                    "gate": gate.gate_id.value,
                    "status": "complete",
                    "gate_open": self._check_gate_open(gate.gate_id),
                }
        return {"error": f"Step '{step_id}' not found in any gate"}

    def check_gate(self, gate_id: GateId) -> dict:
        """Check if a gate is open or locked."""
        gate = self.state.gates.get(gate_id)
        if not gate:
            return {"error": f"Gate '{gate_id}' not found"}

        gate_def = next(
            (g for g in self.config.gates if g.gate_id == gate_id), None
        )
        mandatory_missing: list[str] = []
        optional_missing: list[str] = []

        if gate_def:
            # Track which one-of groups are satisfied
            satisfied_groups: set[str] = set()
            for step_def in gate_def.steps:
                step = gate.steps.get(step_def.step_id)
                if (
                    step
                    and step.status == StepStatus.COMPLETE
                    and step_def.one_of_group
                ):
                    satisfied_groups.add(step_def.one_of_group)

            for step_def in gate_def.steps:
                step = gate.steps.get(step_def.step_id)
                if step and step.status == StepStatus.PENDING:
                    if step_def.mandatory:
                        if step_def.one_of_group:
                            if step_def.one_of_group not in satisfied_groups:
                                mandatory_missing.append(step_def.step_id)
                        else:
                            mandatory_missing.append(step_def.step_id)
                    else:
                        if step_def.one_of_group:
                            if step_def.one_of_group not in satisfied_groups:
                                optional_missing.append(step_def.step_id)
                        else:
                            optional_missing.append(step_def.step_id)

        is_open = len(mandatory_missing) == 0
        return {
            "gate": gate_id.value,
            "status": "open" if is_open else "locked",
            "mandatory_missing": mandatory_missing,
            "optional_missing": optional_missing,
            "blocking": gate_def.blocking if gate_def else True,
        }

    def _check_gate_open(self, gate_id: GateId) -> bool:
        result = self.check_gate(gate_id)
        return result.get("status") == "open"

    def override_gate(self, gate_id: GateId, reason: str) -> dict:
        """Emergency bypass with logged justification."""
        if len(reason.strip()) < 10:
            return {
                "error": "Override reason must be at least 10 characters"
            }

        gate = self.state.gates.get(gate_id)
        if not gate:
            return {"error": f"Gate '{gate_id}' not found"}

        missing = gate.missing_steps
        override = OverrideRecord(
            gate_id=gate_id,
            reason=reason,
            missing_steps=missing,
        )
        self.state.overrides.append(override)

        # Mark all pending steps as skipped
        for step_id in missing:
            gate.steps[step_id].status = StepStatus.SKIPPED

        self.save()
        self._append_archive(
            {"type": "override", "override": override.model_dump(mode="json")}
        )

        return {
            "gate": gate_id.value,
            "status": "overridden",
            "skipped_steps": missing,
            "reason": reason,
        }

    def record_commit(
        self, commit_hash: str, ado_id: str | None = None
    ) -> dict:
        """Record a successful commit and reset pre-commit gate."""
        self.state.commits.append(
            {
                "hash": commit_hash,
                "ado_id": ado_id,
                "timestamp": datetime.now().isoformat(),
            }
        )
        self.state.closeout_pending = True

        # Reset pre-commit gate steps to pending
        pre_commit = self.state.gates.get(GateId.PRE_COMMIT)
        if pre_commit:
            for step in pre_commit.steps.values():
                step.status = StepStatus.PENDING
                step.completed_at = None
                step.evidence = None

        self.save()
        return {
            "commit": commit_hash,
            "pre_commit_reset": True,
            "closeout_pending": True,
        }

    def status(self) -> dict:
        """Full status of all gates."""
        result = {
            "session_id": self.state.session_id,
            "project": self.state.project,
            "closeout_pending": self.state.closeout_pending,
            "commits": len(self.state.commits),
            "overrides": len(self.state.overrides),
            "gates": {},
        }
        for gate_id in GateId:
            result["gates"][gate_id.value] = self.check_gate(gate_id)
        return result

    def reset(self) -> dict:
        """Archive current session and start fresh."""
        if self._state:
            self._append_archive(
                {
                    "type": "session_complete",
                    "session": self._state.model_dump(mode="json"),
                }
            )
        self._state = self._new_session()
        self.save()
        return {"status": "reset", "session_id": self._state.session_id}

    def _append_archive(self, record: dict) -> None:
        """Append a record to the JSONL archive."""
        record["archived_at"] = datetime.now().isoformat()
        with open(self.archive_path, "a") as f:
            f.write(json.dumps(record, default=str) + "\n")
