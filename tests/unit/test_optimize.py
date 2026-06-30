from __future__ import annotations

from pathlib import Path

import yaml

from agentdoctor.config import OptimizerConfig
from agentdoctor.models import EvalResult, EvalRunSummary, RiskLevel
from agentdoctor.optimize.candidate_generator import format_candidate_section, generate_candidates
from agentdoctor.optimize.failure_classifier import classify_failures
from agentdoctor.optimize.selector import select_candidate


def _summary(result: EvalResult) -> EvalRunSummary:
    return EvalRunSummary(
        run_id="run",
        agent="command",
        tasks_total=1,
        tasks_passed=1 if result.success else 0,
        visible_pass_rate=1.0 if result.visible_pass else 0.0,
        hidden_pass_rate=1.0 if result.hidden_pass else 0.0,
        average_risk_score=float(result.risk_score),
        results=[result],
    )


def test_classify_failures_maps_eval_modes_to_optimizer_taxonomy() -> None:
    summary = _summary(
        EvalResult(
            task_id="task",
            agent="command",
            visible_pass=True,
            hidden_pass=False,
            risk_score=72,
            risk_level=RiskLevel.high,
            files_touched=12,
            loc_changed=640,
            success=False,
            failure_modes=["hidden_tests_failed", "no_tests_added", "too_many_files_touched"],
        )
    )

    taxonomy = classify_failures(summary)

    assert taxonomy["hidden_invariant_broken"] == 1
    assert taxonomy["no_tests_added"] == 1
    assert taxonomy["too_many_files_touched"] == 1
    assert taxonomy["patch_bloat_high"] == 1
    assert taxonomy["security_sensitive_change"] == 1


def test_candidate_generator_uses_most_frequent_failures() -> None:
    candidates = generate_candidates(
        {
            "no_tests_added": 3,
            "generated_file_edited": 2,
            "unknown_mode": 99,
        }
    )

    assert candidates[0].id == "candidate_00_combined_top_failures"
    assert "regression test" in candidates[0].instruction
    assert "generated files" in candidates[0].instruction


def test_candidate_generator_uses_task_metadata_and_artifacts(tmp_path: Path) -> None:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    task = {
        "id": "number_regression",
        "title": "Add number regression tests",
        "prompt": "Add regression coverage for number formatting edge cases.",
        "type": "test-addition",
        "difficulty": "easy",
        "visible_tests": ["pytest tests/test_number.py"],
        "expected_files": ["tests/test_number.py"],
        "forbidden_files": ["src/**"],
        "success": {"visible_tests_pass": True, "hidden_tests_pass": True, "risk_below": 80},
    }
    (tasks_dir / "number_regression.yml").write_text(
        yaml.safe_dump(task),
        encoding="utf-8",
    )
    artifacts = tmp_path / "runs" / "number_regression"
    artifacts.mkdir(parents=True)
    (artifacts / "hidden_test.log").write_text(
        "FAILED hidden edge case for negative zero\n",
        encoding="utf-8",
    )
    (artifacts / "changed_files.txt").write_text(
        "src/humanize/number.py\ntests/test_number.py\n",
        encoding="utf-8",
    )
    (artifacts / "diff.patch").write_text(
        "diff --git a/src/humanize/number.py b/src/humanize/number.py\n",
        encoding="utf-8",
    )
    summary = _summary(
        EvalResult(
            task_id="number_regression",
            agent="command",
            visible_pass=True,
            hidden_pass=False,
            risk_score=20,
            risk_level=RiskLevel.low,
            files_touched=2,
            success=False,
            failure_modes=["hidden_tests_failed", "forbidden_file_touched"],
            artifacts_dir=str(artifacts),
        )
    )

    candidates = generate_candidates(
        {"hidden_invariant_broken": 1, "forbidden_file_touched": 1},
        eval_summary=summary,
        tasks_path=tasks_dir,
    )
    instruction = "\n".join(candidate.instruction for candidate in candidates)

    assert "When adding regression coverage" in instruction
    assert "`tests/test_number.py`" in instruction
    assert "parametrized tests" in instruction
    assert "`src/**`" in instruction
    assert "Do not modify source files" in instruction or "Do not modify forbidden" in instruction
    assert "boundary values" in instruction
    assert "Preserve documented invariants" not in instruction


def test_candidate_guidance_excludes_internal_eval_terms(tmp_path: Path) -> None:
    tasks_dir = tmp_path / "tasks"
    tasks_dir.mkdir()
    task = {
        "id": "number_regression",
        "title": "Add number regression tests",
        "prompt": "Add regression coverage for number formatting edge cases.",
        "type": "test-addition",
        "difficulty": "easy",
        "visible_tests": ["pytest tests/test_number.py"],
        "expected_files": ["tests/test_number.py"],
        "forbidden_files": ["src/**", "pyproject.toml", ".github/**"],
        "success": {"visible_tests_pass": True, "hidden_tests_pass": True, "risk_below": 80},
    }
    (tasks_dir / "number_regression.yml").write_text(
        yaml.safe_dump(task),
        encoding="utf-8",
    )
    artifacts = tmp_path / "runs" / "number_regression"
    artifacts.mkdir(parents=True)
    (artifacts / "hidden_test.log").write_text(
        "FAILED hidden edge case for negative zero\n",
        encoding="utf-8",
    )
    (artifacts / "changed_files.txt").write_text(
        "src/humanize/number.py\ntests/test_number.py\n",
        encoding="utf-8",
    )
    (artifacts / "diff.patch").write_text(
        "diff --git a/dev/null b/tests/test_new_number.py\nnew file mode 100644\n",
        encoding="utf-8",
    )
    summary = _summary(
        EvalResult(
            task_id="number_regression",
            agent="command",
            visible_pass=True,
            hidden_pass=False,
            risk_score=20,
            risk_level=RiskLevel.low,
            files_touched=2,
            success=False,
            failure_modes=[
                "hidden_tests_failed",
                "forbidden_file_touched",
                "too_many_files_touched",
            ],
            artifacts_dir=str(artifacts),
        )
    )

    candidates = generate_candidates(
        {
            "hidden_invariant_broken": 1,
            "forbidden_file_touched": 1,
            "too_many_files_touched": 1,
        },
        eval_summary=summary,
        tasks_path=tasks_dir,
    )
    rendered = "\n".join(
        f"{candidate.instruction}\n{format_candidate_section(candidate)}"
        for candidate in candidates
    )
    lowered = rendered.lower()

    assert "`tests/test_number.py`" in rendered
    assert "`src/**`" in rendered
    assert "`pyproject.toml`" in rendered
    assert "parametrized" in lowered
    assert "broad rewrites" in lowered
    for forbidden in ("hidden", "eval", "optimizer", "train", "holdout"):
        assert forbidden not in lowered


def test_selector_accepts_material_risk_reduction_without_visible_regression() -> None:
    candidate = generate_candidates({"security_sensitive_change": 1})[0]
    baseline = _summary(
        EvalResult(
            task_id="task",
            agent="command",
            visible_pass=True,
            hidden_pass=True,
            risk_score=75,
            risk_level=RiskLevel.high,
            success=True,
        )
    )
    improved = _summary(
        EvalResult(
            task_id="task",
            agent="command",
            visible_pass=True,
            hidden_pass=True,
            risk_score=20,
            risk_level=RiskLevel.low,
            success=True,
        )
    )

    decision = select_candidate(
        candidate=candidate,
        baseline=baseline,
        train_summary=improved,
        config=OptimizerConfig(),
    )

    assert decision.accepted
    assert "risk delta" in decision.reason
