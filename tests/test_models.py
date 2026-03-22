"""Tests for Pydantic models."""
from workflow_gate.models import (
    GateId,
    GateState,
    SessionState,
    StepRecord,
    StepStatus,
    WorkflowConfig,
    GateDefinition,
    StepDefinition,
)


def test_step_record_defaults():
    step = StepRecord(step_id="test")
    assert step.status == StepStatus.PENDING
    assert step.completed_at is None
    assert step.evidence is None


def test_gate_state_is_open_when_all_complete():
    gate = GateState(
        gate_id=GateId.PRE_CODE,
        steps={
            "a": StepRecord(step_id="a", status=StepStatus.COMPLETE),
            "b": StepRecord(step_id="b", status=StepStatus.COMPLETE),
        },
    )
    assert gate.is_open is True
    assert gate.missing_steps == []


def test_gate_state_is_locked_when_pending():
    gate = GateState(
        gate_id=GateId.PRE_CODE,
        steps={
            "a": StepRecord(step_id="a", status=StepStatus.COMPLETE),
            "b": StepRecord(step_id="b", status=StepStatus.PENDING),
        },
    )
    assert gate.is_open is False
    assert gate.missing_steps == ["b"]


def test_gate_state_skipped_counts_as_open():
    gate = GateState(
        gate_id=GateId.PRE_CODE,
        steps={
            "a": StepRecord(step_id="a", status=StepStatus.SKIPPED),
        },
    )
    assert gate.is_open is True


def test_gate_state_empty_steps_is_open():
    gate = GateState(gate_id=GateId.PRE_CODE)
    assert gate.is_open is True


def test_session_state_defaults():
    session = SessionState(session_id="test123")
    assert session.closeout_pending is False
    assert session.commits == []
    assert session.overrides == []
    assert session.gates == {}


def test_session_state_serialisation():
    session = SessionState(session_id="test123", project="my-project")
    data = session.model_dump(mode="json")
    restored = SessionState.model_validate(data)
    assert restored.session_id == "test123"
    assert restored.project == "my-project"


def test_workflow_config_validation():
    config = WorkflowConfig(
        project="my-project",
        gates=[
            GateDefinition(
                gate_id=GateId.PRE_CODE,
                description="Pre-code gate",
                steps=[
                    StepDefinition(
                        step_id="configs_read",
                        description="Read configs",
                        mandatory=True,
                    ),
                ],
            ),
        ],
    )
    assert config.project == "my-project"
    assert len(config.gates) == 1
    assert len(config.gates[0].steps) == 1
    assert config.gates[0].steps[0].mandatory is True


def test_gate_id_values():
    assert GateId.PRE_CODE.value == "pre_code"
    assert GateId.PRE_COMMIT.value == "pre_commit"
    assert GateId.POST_COMMIT.value == "post_commit"
