"""Collect local AgentDoctor artifacts into a report bundle."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from agentdoctor.models import EvalRunSummary, OptimizationReport, RepoScanResult, RiskReport
from agentdoctor.scan import scan_repository


@dataclass(frozen=True)
class ReportBundle:
    """Normalized report inputs discovered from the local repository."""

    root: Path
    scan: RepoScanResult
    risk_reports: list[RiskReport] = field(default_factory=list)
    eval_summaries: list[EvalRunSummary] = field(default_factory=list)
    optimization_reports: list[OptimizationReport] = field(default_factory=list)
    artifact_paths: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _artifact_json_files(root: Path) -> list[Path]:
    candidates: list[Path] = []
    agentdoctor_dir = root / ".agentdoctor"
    if agentdoctor_dir.exists():
        candidates.extend(agentdoctor_dir.rglob("*.json"))
    for name in ("risk.json", "scan.json", "eval_summary.json", "optimization_report.json"):
        path = root / name
        if path.exists():
            candidates.append(path)
    return sorted(set(candidates))


def collect_report_bundle(root: str | Path) -> ReportBundle:
    """Scan the repo and load known report artifacts if they exist."""

    repo_root = Path(root).resolve()
    scan = scan_repository(repo_root)
    risk_reports: list[RiskReport] = []
    eval_summaries: list[EvalRunSummary] = []
    optimization_reports: list[OptimizationReport] = []
    artifact_paths: list[str] = []
    warnings: list[str] = []

    for path in _artifact_json_files(repo_root):
        payload = _read_json(path)
        if payload is None:
            warnings.append(f"Could not parse JSON artifact: {_relative(path, repo_root)}")
            continue
        rel = _relative(path, repo_root)
        artifact_paths.append(rel)
        try:
            if path.name in {"summary.json", "eval_summary.json"}:
                eval_summaries.append(EvalRunSummary.model_validate(payload))
            elif path.name in {"report.json", "optimization_report.json"}:
                if "baseline" in payload and "failure_taxonomy" in payload:
                    optimization_reports.append(OptimizationReport.model_validate(payload))
            elif path.name == "risk.json":
                risk_reports.append(RiskReport.model_validate(payload))
        except ValidationError as exc:
            warnings.append(f"Skipped unsupported artifact {rel}: {exc.errors()[0]['msg']}")

    return ReportBundle(
        root=repo_root,
        scan=scan,
        risk_reports=risk_reports,
        eval_summaries=eval_summaries,
        optimization_reports=optimization_reports,
        artifact_paths=artifact_paths,
        warnings=warnings,
    )


def load_eval_summary(path: str | Path) -> EvalRunSummary:
    """Load an eval summary from a run directory or JSON file."""

    selected = Path(path)
    if selected.is_dir():
        selected = selected / "summary.json"
    payload = _read_json(selected)
    if payload is None:
        msg = f"Could not read eval summary JSON from {selected}"
        raise ValueError(msg)
    try:
        return EvalRunSummary.model_validate(payload)
    except ValidationError as exc:
        msg = f"{selected} is not an eval summary: {exc.errors()[0]['msg']}"
        raise ValueError(msg) from exc
