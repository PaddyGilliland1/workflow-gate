"""Tests for StateManager."""
import json
from pathlib import Path

import pytest

from workflow_gate.models import (
    GateDefinition,
    GateId,
    StepDefinition,
    WorkflowConfig,
)
from workflow_gate.state_manager import StateManager


@pytest.fixture
def config() -> WorkflowConfig:
    return WorkflowConfig(
        project="test-project",
        gates=[
            GateDefinition(
                gate_id=GateId.PRE_CODE,
                description="Pre-code gate",
                blocking=True,
                steps=[
                    StepDefinition(
                        step_id="configs_read",
                        description="Read configs",
                        mandatory=True,
                    ),
                    StepDefinition(
                        step_id="ado_reviewed",
                        description="Review ADO",
                        mandatory=True,
                    ),
                    StepDefinition(
                        step_id="todo_aligned",
                        description="Align TODO",
                        mandatory=False,
                    ),
                ],
            ),
            GateDefinition(
                gate_id=GateId.PRE_COMMIT,
                description="Pre-commit gate",
                blocking=True,
                steps=[
                    StepDefinition(
                        step_id="tests_passed",
                        description="Tests pass",
                        mandatory=True,
                    ),
                    StepDefinition(
                        step_id="ado_id_in_message",
                        description="ADO ID present",
                        mandatory=True,
                    ),
                    StepDefinition(
                        step_id="prebuild_validated",
                        description="Full prebuild",
                        mandatory=False,
                        one_of_group="validation",
                    ),
                    StepDefinition(
                        step_id="quick_validation",
                        description="Quick validation",
                        mandatory=False,
                        one_of_group="validation",
                    ),
                ],
            ),
            GateDefinition(
                gate_id=GateId.POST_COMMIT,
                description="Post-commit",
                blocking=False,
                steps=[
                    StepDefinition(
                        step_id="ado_updated",
                        description="ADO updated",
                        mandatory=False,
                    ),
                ],
            ),
        ],
    )


@pytest.fixture
def manager(tmp_path: Path, config: WorkflowConfig) -> StateManager:
    state_path = tmp_path / ".workflow-gate-state.json"
    archive_path = tmp_path / ".workflow-gate-archive.jsonl"
    return StateManager(state_path, archive_path, config)


class TestCompleteStep:
    def test_complete_known_step(self, manager: StateManager):
        result = manager.complete_step("configs_read", "All 3 files read")
        assert result["step_id"] == "configs_read"
        assert result["gate"] == "pre_code"
        assert result["status"] == "complete"

    def test_complete_unknown_step(self, manager: StateManager):
        result = manager.complete_step("nonexistent")
        assert "error" in result

    def test_gate_opens_when_mandatory_complete(self, manager: StateManager):
        manager.complete_step("configs_read")
        result = manager.complete_step("ado_reviewed")
        assert result["gate_open"] is True

    def test_gate_locked_when_mandatory_missing(self, manager: StateManager):
        result = manager.complete_step("configs_read")
        assert result["gate_open"] is False

    def test_optional_step_does_not_affect_gate(self, manager: StateManager):
        manager.complete_step("configs_read")
        manager.complete_step("ado_reviewed")
        result = manager.check_gate(GateId.PRE_CODE)
        assert result["status"] == "open"
        assert "todo_aligned" in result["optional_missing"]

    def test_evidence_stored(self, manager: StateManager):
        manager.complete_step("configs_read", "Read 3 files")
        step = manager.state.gates[GateId.PRE_CODE].steps["configs_read"]
        assert step.evidence == "Read 3 files"
        assert step.completed_at is not None


class TestCheckGate:
    def test_locked_gate(self, manager: StateManager):
        result = manager.check_gate(GateId.PRE_CODE)
        assert result["status"] == "locked"
        assert "configs_read" in result["mandatory_missing"]
        assert "ado_reviewed" in result["mandatory_missing"]

    def test_open_gate(self, manager: StateManager):
        manager.complete_step("configs_read")
        manager.complete_step("ado_reviewed")
        result = manager.check_gate(GateId.PRE_CODE)
        assert result["status"] == "open"
        assert result["mandatory_missing"] == []

    def test_unknown_gate(self, manager: StateManager):
        result = manager.check_gate(GateId("pre_code"))
        assert result["status"] in ("locked", "open")

    def test_post_commit_not_blocking(self, manager: StateManager):
        result = manager.check_gate(GateId.POST_COMMIT)
        assert result["blocking"] is False

    def test_one_of_group_satisfied_by_one(self, manager: StateManager):
        manager.complete_step("tests_passed")
        manager.complete_step("ado_id_in_message")
        manager.complete_step("prebuild_validated")
        result = manager.check_gate(GateId.PRE_COMMIT)
        assert result["status"] == "open"
        # quick_validation should NOT be in missing since group is satisfied
        assert "quick_validation" not in result["mandatory_missing"]
        assert "quick_validation" not in result["optional_missing"]

    def test_one_of_group_none_satisfied(self, manager: StateManager):
        manager.complete_step("tests_passed")
        manager.complete_step("ado_id_in_message")
        result = manager.check_gate(GateId.PRE_COMMIT)
        # Both are optional so gate should still be open
        assert result["status"] == "open"
        assert "prebuild_validated" in result["optional_missing"]


class TestOverrideGate:
    def test_override_success(self, manager: StateManager):
        result = manager.override_gate(
            GateId.PRE_CODE, "User said skip init for quick typo fix"
        )
        assert result["status"] == "overridden"
        assert len(result["skipped_steps"]) > 0

    def test_override_short_reason_rejected(self, manager: StateManager):
        result = manager.override_gate(GateId.PRE_CODE, "skip")
        assert "error" in result

    def test_override_logged_to_state(self, manager: StateManager):
        manager.override_gate(
            GateId.PRE_CODE, "Quick fix requested by user"
        )
        assert len(manager.state.overrides) == 1
        assert manager.state.overrides[0].gate_id == GateId.PRE_CODE

    def test_override_logged_to_archive(
        self, manager: StateManager, tmp_path: Path
    ):
        manager.override_gate(
            GateId.PRE_CODE, "Emergency fix for production"
        )
        archive_path = tmp_path / ".workflow-gate-archive.jsonl"
        assert archive_path.exists()
        lines = archive_path.read_text().strip().split("\n")
        assert len(lines) == 1
        record = json.loads(lines[0])
        assert record["type"] == "override"

    def test_override_opens_gate(self, manager: StateManager):
        manager.override_gate(
            GateId.PRE_CODE, "User explicitly requested skip"
        )
        result = manager.check_gate(GateId.PRE_CODE)
        assert result["status"] == "open"


class TestRecordCommit:
    def test_record_commit(self, manager: StateManager):
        # Complete pre-commit steps first
        manager.complete_step("tests_passed")
        manager.complete_step("ado_id_in_message")

        result = manager.record_commit("abc1234", "ADO-12345")
        assert result["commit"] == "abc1234"
        assert result["pre_commit_reset"] is True
        assert result["closeout_pending"] is True

    def test_pre_commit_reset_after_commit(self, manager: StateManager):
        manager.complete_step("tests_passed")
        manager.complete_step("ado_id_in_message")
        manager.record_commit("abc1234")

        result = manager.check_gate(GateId.PRE_COMMIT)
        assert result["status"] == "locked"
        assert "tests_passed" in result["mandatory_missing"]

    def test_closeout_pending_set(self, manager: StateManager):
        manager.record_commit("abc1234")
        assert manager.state.closeout_pending is True


class TestStatus:
    def test_status_shows_all_gates(self, manager: StateManager):
        result = manager.status()
        assert "pre_code" in result["gates"]
        assert "pre_commit" in result["gates"]
        assert "post_commit" in result["gates"]
        assert result["project"] == "test-project"

    def test_status_after_work(self, manager: StateManager):
        manager.complete_step("configs_read")
        manager.record_commit("abc1234")
        result = manager.status()
        assert result["commits"] == 1
        assert result["closeout_pending"] is True


class TestReset:
    def test_reset_creates_fresh_session(self, manager: StateManager):
        manager.complete_step("configs_read")
        old_id = manager.state.session_id
        result = manager.reset()
        assert result["status"] == "reset"
        assert result["session_id"] != old_id

    def test_reset_archives_old_session(
        self, manager: StateManager, tmp_path: Path
    ):
        manager.complete_step("configs_read")
        manager.reset()
        archive_path = tmp_path / ".workflow-gate-archive.jsonl"
        assert archive_path.exists()
        lines = archive_path.read_text().strip().split("\n")
        record = json.loads(lines[0])
        assert record["type"] == "session_complete"

    def test_reset_clears_state(self, manager: StateManager):
        manager.complete_step("configs_read")
        manager.record_commit("abc1234")
        manager.reset()
        assert manager.state.closeout_pending is False
        assert len(manager.state.commits) == 0
        result = manager.check_gate(GateId.PRE_CODE)
        assert result["status"] == "locked"


class TestPersistence:
    def test_state_persists_to_file(
        self, manager: StateManager, tmp_path: Path
    ):
        manager.complete_step("configs_read")
        state_path = tmp_path / ".workflow-gate-state.json"
        assert state_path.exists()
        data = json.loads(state_path.read_text())
        assert data["project"] == "test-project"

    def test_state_loads_from_file(
        self, tmp_path: Path, config: WorkflowConfig
    ):
        state_path = tmp_path / ".workflow-gate-state.json"
        archive_path = tmp_path / ".workflow-gate-archive.jsonl"

        # Create and save state
        mgr1 = StateManager(state_path, archive_path, config)
        mgr1.complete_step("configs_read")
        session_id = mgr1.state.session_id

        # Load in new manager
        mgr2 = StateManager(state_path, archive_path, config)
        assert mgr2.state.session_id == session_id
        step = mgr2.state.gates[GateId.PRE_CODE].steps["configs_read"]
        assert step.status.value == "complete"
