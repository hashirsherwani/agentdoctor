"""Shared pydantic models for AgentDoctor."""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Severity(StrEnum):
    info = "info"
    warning = "warning"
    high = "high"
    error = "error"


class RiskLevel(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class ChangeStatus(StrEnum):
    added = "added"
    modified = "modified"
    deleted = "deleted"
    renamed = "renamed"
    binary = "binary"


class TaskType(StrEnum):
    bugfix = "bugfix"
    feature = "feature"
    refactor = "refactor"
    test_addition = "test-addition"
    docs_code_sync = "docs-code-sync"
    performance = "performance"
    security_hardening = "security-hardening"
    dependency_upgrade = "dependency-upgrade"


class Difficulty(StrEnum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class Split(StrEnum):
    train = "train"
    holdout = "holdout"
    all = "all"


class Finding(BaseModel):
    """A scanner or quality finding shown to users and automation."""

    model_config = ConfigDict(use_enum_values=True)

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    severity: Severity = Severity.info
    path: str | None = None
    recommendation: str | None = None


class CommandSet(BaseModel):
    """Commands AgentDoctor can recommend or run for a repository."""

    install: list[str] = Field(default_factory=list)
    test: list[str] = Field(default_factory=list)
    docs: list[str] = Field(default_factory=list)
    benchmark: list[str] = Field(default_factory=list)
    lint: list[str] = Field(default_factory=list)
    typecheck: list[str] = Field(default_factory=list)

    @field_validator("install", "test", "docs", "benchmark", "lint", "typecheck")
    @classmethod
    def commands_must_be_non_empty(cls, commands: list[str]) -> list[str]:
        for command in commands:
            if not command.strip():
                msg = "commands must not be blank"
                raise ValueError(msg)
        return commands


class RepoScanResult(BaseModel):
    """Facts collected by the repository scanner."""

    root: str
    languages: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    package_managers: list[str] = Field(default_factory=list)
    commands: CommandSet = Field(default_factory=CommandSet)
    ci_files: list[str] = Field(default_factory=list)
    generated_paths: list[str] = Field(default_factory=list)
    public_api_paths: list[str] = Field(default_factory=list)
    dangerous_paths: list[str] = Field(default_factory=list)
    existing_instruction_files: list[str] = Field(default_factory=list)
    readiness_score: int = Field(ge=0, le=100)
    findings: list[Finding] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)

    @property
    def test_commands(self) -> list[str]:
        return self.commands.test

    @property
    def lint_commands(self) -> list[str]:
        return self.commands.lint

    @property
    def typecheck_commands(self) -> list[str]:
        return self.commands.typecheck


class ChangedFile(BaseModel):
    """A file-level summary from a patch."""

    model_config = ConfigDict(use_enum_values=True)

    path: str
    status: ChangeStatus = ChangeStatus.modified
    old_path: str | None = None
    additions: int = Field(default=0, ge=0)
    deletions: int = Field(default=0, ge=0)
    is_binary: bool = False
    hunks: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def renamed_files_need_old_path(self) -> ChangedFile:
        if self.status == ChangeStatus.renamed and not self.old_path:
            msg = "renamed files require old_path"
            raise ValueError(msg)
        return self


class RiskReason(BaseModel):
    """A transparent scoring reason contributing to a risk report."""

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)
    points: int = Field(ge=0)
    files: list[str] = Field(default_factory=list)


class RiskReport(BaseModel):
    """Patch risk score and review guidance."""

    model_config = ConfigDict(use_enum_values=True)

    score: int = Field(ge=0, le=100)
    level: RiskLevel
    reasons: list[RiskReason] = Field(default_factory=list)
    changed_files: list[ChangedFile] = Field(default_factory=list)
    patch_bloat_score: float | None = Field(default=None, ge=0)
    risky_paths_touched: list[str] = Field(default_factory=list)
    reviewer_focus: list[str] = Field(default_factory=list)
    suggested_actions: list[str] = Field(default_factory=list)


class RiskExpectations(BaseModel):
    """Task-specific risk limits used by eval grading."""

    max_files_touched: int | None = Field(default=None, ge=1)
    max_risk_score: int = Field(default=80, ge=0, le=100)
    require_tests: bool = True
    public_api_change_allowed: bool = False


class SuccessCriteria(BaseModel):
    """Success criteria from an eval task."""

    visible_tests_pass: bool = True
    hidden_tests_pass: bool = True
    risk_below: int = Field(default=80, ge=0, le=100)
    forbidden_files_untouched: bool = True
    expected_files_touched: bool = True


class EvalTask(BaseModel):
    """A coding-agent eval task loaded from YAML."""

    model_config = ConfigDict(use_enum_values=True)

    id: str = Field(pattern=r"^[a-zA-Z0-9_\-]+$")
    title: str = Field(min_length=1)
    prompt: str = Field(min_length=1)
    type: TaskType
    difficulty: Difficulty
    split: Split = Split.all
    visible_tests: list[str] = Field(min_length=1)
    hidden_tests: list[str] = Field(default_factory=list)
    expected_files: list[str] = Field(default_factory=list)
    allowed_files: list[str] = Field(default_factory=list)
    forbidden_files: list[str] = Field(default_factory=list)
    timeout_seconds: int | None = Field(default=None, ge=1)
    risk_expectations: RiskExpectations = Field(default_factory=RiskExpectations)
    success: SuccessCriteria


class EvalResult(BaseModel):
    """Result for a single task run."""

    task_id: str
    agent: str
    visible_pass: bool
    hidden_pass: bool
    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel = RiskLevel.low
    files_touched: int = Field(default=0, ge=0)
    loc_changed: int = Field(default=0, ge=0)
    forbidden_files_touched: list[str] = Field(default_factory=list)
    tests_added: bool = False
    success: bool
    failure_modes: list[str] = Field(default_factory=list)
    artifacts_dir: str | None = None


class EvalRunSummary(BaseModel):
    """Aggregate result for an eval run."""

    run_id: str
    agent: str
    tasks_total: int = Field(ge=0)
    tasks_passed: int = Field(ge=0)
    visible_pass_rate: float = Field(ge=0, le=1)
    hidden_pass_rate: float = Field(ge=0, le=1)
    average_risk_score: float = Field(ge=0, le=100)
    results: list[EvalResult] = Field(default_factory=list)
    output_dir: str | None = None

    @model_validator(mode="after")
    def passed_cannot_exceed_total(self) -> EvalRunSummary:
        if self.tasks_passed > self.tasks_total:
            msg = "tasks_passed cannot exceed tasks_total"
            raise ValueError(msg)
        return self


class OptimizationReport(BaseModel):
    """Before/after optimizer evidence and accepted instruction edits."""

    target_file: str = "AGENTS.md"
    baseline: EvalRunSummary
    candidate: EvalRunSummary | None = None
    accepted_changes: list[str] = Field(default_factory=list)
    rejected_changes: list[str] = Field(default_factory=list)
    failure_taxonomy: dict[str, int] = Field(default_factory=dict)
    report_dir: str | None = None
    applied: bool = False


def normalize_repo_path(path: str | Path) -> str:
    """Return a stable string path without requiring the path to exist."""

    return str(Path(path))
