"""Load workflow step configuration from JSON file."""
from __future__ import annotations

import json
from pathlib import Path

from .models import WorkflowConfig


def load_config(config_path: Path) -> WorkflowConfig:
    """Load and validate workflow configuration from JSON file."""
    if not config_path.exists():
        return WorkflowConfig(project="unknown")

    data = json.loads(config_path.read_text())
    return WorkflowConfig.model_validate(data)
