from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from agentdoctor.config import DEFAULT_DANGEROUS_PATHS, AgentDoctorConfig, load_config


def test_load_config_returns_defaults_when_missing(tmp_path: Path) -> None:
    config = load_config(tmp_path / "agentdoctor.yml")

    assert config.version == 1
    assert config.source_path is None
    assert "src/**" in config.risk.require_tests_for
    assert ".github/workflows/**" in config.risk.dangerous_paths
    assert config.eval.tasks_dir == ".agentdoctor/tasks"


def test_load_config_merges_fixture_values(tmp_path: Path) -> None:
    config_path = tmp_path / "agentdoctor.yml"
    config_path.write_text(
        """
version: 1
repo:
  name: sample
commands:
  test:
    - pytest
risk:
  fail_on: high
eval:
  timeout_seconds: 120
""",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.source_path == str(config_path)
    assert config.repo.name == "sample"
    assert config.commands.test == ["pytest"]
    assert config.commands.lint == []
    assert config.risk.fail_on == "high"
    assert config.risk.dangerous_paths == DEFAULT_DANGEROUS_PATHS
    assert config.eval.timeout_seconds == 120


def test_config_rejects_absolute_path_patterns() -> None:
    with pytest.raises(ValidationError, match="repo-relative"):
        AgentDoctorConfig(risk={"generated_paths": ["C:/tmp/generated/**"]})


def test_config_rejects_non_mapping_yaml(tmp_path: Path) -> None:
    config_path = tmp_path / "agentdoctor.yml"
    config_path.write_text("- not\n- mapping\n", encoding="utf-8")

    with pytest.raises(ValueError, match="must contain a YAML mapping"):
        load_config(config_path)
