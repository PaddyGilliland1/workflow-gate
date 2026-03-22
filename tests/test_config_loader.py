"""Tests for config loader."""
import json
from pathlib import Path

from workflow_gate.config_loader import load_config


def test_load_valid_config(tmp_path: Path):
    config_file = tmp_path / "workflow-steps.json"
    config_file.write_text(
        json.dumps(
            {
                "project": "test",
                "version": "1.0.0",
                "gates": [
                    {
                        "gate_id": "pre_code",
                        "description": "Pre-code",
                        "blocking": True,
                        "steps": [
                            {
                                "step_id": "init",
                                "description": "Init",
                                "mandatory": True,
                            }
                        ],
                    }
                ],
            }
        )
    )
    config = load_config(config_file)
    assert config.project == "test"
    assert len(config.gates) == 1
    assert config.gates[0].steps[0].step_id == "init"


def test_missing_file_returns_default(tmp_path: Path):
    config = load_config(tmp_path / "nonexistent.json")
    assert config.project == "unknown"
    assert config.gates == []


def test_full_multistack_config(tmp_path: Path):
    """Test loading a realistic multi-stack project config."""
    config_file = tmp_path / "workflow-steps.json"
    config_file.write_text(
        json.dumps(
            {
                "project": "my-app",
                "gates": [
                    {
                        "gate_id": "pre_code",
                        "description": "Session setup",
                        "blocking": True,
                        "steps": [
                            {
                                "step_id": "configs_read",
                                "description": "Read configs",
                                "mandatory": True,
                            },
                            {
                                "step_id": "git_status_checked",
                                "description": "Git status",
                                "mandatory": True,
                            },
                            {
                                "step_id": "ado_reviewed",
                                "description": "ADO review",
                                "mandatory": True,
                            },
                        ],
                    },
                    {
                        "gate_id": "pre_commit",
                        "description": "Validation",
                        "blocking": True,
                        "steps": [
                            {
                                "step_id": "python_tests_passed",
                                "description": "Python tests",
                                "mandatory": True,
                            },
                            {
                                "step_id": "rust_tests_passed",
                                "description": "Rust tests",
                                "mandatory": True,
                            },
                        ],
                    },
                    {
                        "gate_id": "post_commit",
                        "description": "Closeout",
                        "blocking": False,
                        "steps": [
                            {
                                "step_id": "ado_updated",
                                "description": "ADO updated",
                                "mandatory": False,
                            },
                        ],
                    },
                ],
            }
        )
    )
    config = load_config(config_file)
    assert config.project == "my-app"
    assert len(config.gates) == 3
    assert config.gates[2].blocking is False
