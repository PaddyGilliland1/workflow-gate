"""Pydantic v2 models for Workflow Gate state management."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class GateId(str, Enum):
    PRE_CODE = "pre_code"
    PRE_COMMIT = "pre_commit"
    POST_COMMIT = "post_commit"


class StepStatus(str, Enum):
    PENDING = "pending"
    COMPLETE = "complete"
    SKIPPED = "skipped"


class StepRecord(BaseModel):
    """A single workflow step and its current status."""

    step_id: str
    status: StepStatus = StepStatus.PENDING
    completed_at: datetime | None = None
    evidence: str | None = None


class GateState(BaseModel):
    """State of a single gate."""

    gate_id: GateId
    steps: dict[str, StepRecord] = Field(default_factory=dict)

    @property
    def is_open(self) -> bool:
        """Gate is open when all steps are complete or skipped."""
        return all(
            s.status in (StepStatus.COMPLETE, StepStatus.SKIPPED)
            for s in self.steps.values()
        )

    @property
    def missing_steps(self) -> list[str]:
        return [
            sid
            for sid, s in self.steps.items()
            if s.status == StepStatus.PENDING
        ]


class OverrideRecord(BaseModel):
    """Record of a gate override for audit trail."""

    gate_id: GateId
    reason: str
    timestamp: datetime = Field(default_factory=datetime.now)
    missing_steps: list[str] = Field(default_factory=list)


class SessionState(BaseModel):
    """Complete workflow state for a session."""

    session_id: str
    started_at: datetime = Field(default_factory=datetime.now)
    project: str = ""
    gates: dict[GateId, GateState] = Field(default_factory=dict)
    overrides: list[OverrideRecord] = Field(default_factory=list)
    commits: list[dict[str, Any]] = Field(default_factory=list)
    closeout_pending: bool = False


class StepDefinition(BaseModel):
    """Step definition from workflow-steps.json config."""

    step_id: str
    description: str
    mandatory: bool = True
    gate: GateId = GateId.PRE_CODE
    one_of_group: str | None = None


class GateDefinition(BaseModel):
    """Gate definition from workflow-steps.json config."""

    gate_id: GateId
    description: str
    blocking: bool = True
    steps: list[StepDefinition] = Field(default_factory=list)


class WorkflowConfig(BaseModel):
    """Complete workflow configuration loaded from workflow-steps.json."""

    project: str
    version: str = "1.0.0"
    gates: list[GateDefinition] = Field(default_factory=list)
