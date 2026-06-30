"""AgentDoctor configuration loading and defaults."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator

from agentdoctor.models import CommandSet

DEFAULT_GENERATED_PATHS = [
    "generated/**",
    "**/generated/**",
    "dist/**",
    "build/**",
    "coverage/**",
    "**/*_pb2.py",
    "**/*.generated.*",
    "**/openapi/**",
    "**/prisma/generated/**",
]

DEFAULT_PUBLIC_API_PATHS = [
    "src/**/__init__.py",
    "src/**/api.py",
    "src/**/public.py",
    "packages/*/src/index.ts",
    "src/index.ts",
    "index.ts",
]

DEFAULT_DANGEROUS_PATHS = [
    ".github/workflows/**",
    "**/auth/**",
    "**/security/**",
    "**/payment/**",
    "**/billing/**",
    "**/migrations/**",
    "**/schema/**",
    "Dockerfile",
    "docker-compose*.yml",
    "terraform/**",
    "infra/**",
]


class RepoConfig(BaseModel):
    name: str = "auto"
    primary_language: str = "auto"
    package_manager: str = "auto"


class RiskConfig(BaseModel):
    generated_paths: list[str] = Field(default_factory=lambda: DEFAULT_GENERATED_PATHS.copy())
    public_api_paths: list[str] = Field(default_factory=lambda: DEFAULT_PUBLIC_API_PATHS.copy())
    dangerous_paths: list[str] = Field(default_factory=lambda: DEFAULT_DANGEROUS_PATHS.copy())
    require_tests_for: list[str] = Field(default_factory=lambda: ["src/**"])
    fail_on: str = Field(default="never", pattern=r"^(never|high|critical)$")

    @field_validator(
        "generated_paths",
        "public_api_paths",
        "dangerous_paths",
        "require_tests_for",
    )
    @classmethod
    def path_patterns_must_be_usable(cls, patterns: list[str]) -> list[str]:
        for pattern in patterns:
            if not pattern.strip():
                msg = "path patterns must not be blank"
                raise ValueError(msg)
            if Path(pattern).is_absolute():
                msg = f"path pattern must be repo-relative: {pattern}"
                raise ValueError(msg)
        return patterns


class EvalConfig(BaseModel):
    tasks_dir: str = ".agentdoctor/tasks"
    hidden_tests_dir: str = ".agentdoctor/hidden"
    timeout_seconds: int = Field(default=900, ge=1)
    max_files_touched: int = Field(default=8, ge=1)


class OptimizerConfig(BaseModel):
    train_split: float = Field(default=0.7, ge=0, le=1)
    max_instruction_bytes: int = Field(default=24_000, ge=1000)
    min_improvement_abs: float = Field(default=0.05, ge=0)
    reject_if_patch_bloat_worsens: bool = True


class AgentDoctorConfig(BaseModel):
    version: int = Field(default=1, ge=1)
    repo: RepoConfig = Field(default_factory=RepoConfig)
    commands: CommandSet = Field(default_factory=CommandSet)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    eval: EvalConfig = Field(default_factory=EvalConfig)
    optimizer: OptimizerConfig = Field(default_factory=OptimizerConfig)
    source_path: str | None = None


def default_config() -> AgentDoctorConfig:
    return AgentDoctorConfig()


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(path: str | Path = "agentdoctor.yml") -> AgentDoctorConfig:
    """Load an AgentDoctor config file, merging missing sections with defaults."""

    config_path = Path(path)
    defaults = default_config().model_dump(exclude={"source_path"})
    if not config_path.exists():
        return AgentDoctorConfig(**defaults)

    with config_path.open("r", encoding="utf-8") as handle:
        raw = yaml.safe_load(handle) or {}
    if not isinstance(raw, dict):
        msg = f"{config_path} must contain a YAML mapping"
        raise ValueError(msg)

    merged = _deep_merge(defaults, raw)
    merged["source_path"] = str(config_path)
    return AgentDoctorConfig(**merged)
