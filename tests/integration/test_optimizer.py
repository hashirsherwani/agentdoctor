from __future__ import annotations

import sys
from pathlib import Path

import yaml

from agentdoctor.config import load_config
from agentdoctor.optimize.candidate_generator import InstructionCandidate
from agentdoctor.optimize.evaluator import evaluate_candidate
from agentdoctor.optimize.runner import optimize_instructions


def test_optimizer_saves_baseline_candidates_and_report(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    tasks_dir = tmp_path / "tasks"
    output_dir = tmp_path / "optimization"
    repo_dir.mkdir()
    tasks_dir.mkdir()
    (repo_dir / "AGENTS.md").write_text("# Repo Instructions\n", encoding="utf-8")
    (tasks_dir / "hidden_failure.yml").write_text(
        yaml.safe_dump(
            {
                "id": "hidden_failure",
                "title": "Hidden failure task",
                "prompt": "Write the fake marker file.",
                "type": "bugfix",
                "difficulty": "easy",
                "visible_tests": [
                    "python -c \"from pathlib import Path; "
                    "assert Path('.agentdoctor_fake_result.txt').exists()\""
                ],
                "hidden_tests": ["python -c \"raise SystemExit(1)\""],
                "expected_files": [".agentdoctor_fake_result.txt"],
                "risk_expectations": {"max_risk_score": 80, "require_tests": False},
                "success": {
                    "visible_tests_pass": True,
                    "hidden_tests_pass": True,
                    "risk_below": 80,
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    report = optimize_instructions(
        root=repo_dir,
        tasks_path=tasks_dir,
        agent="command",
        agent_command=(
            f'"{sys.executable}" "'
            f'{Path("tests/fixtures/fake_agent.py").resolve()}" '
            "{prompt_file} {repo_dir}"
        ),
        output=output_dir,
    )

    assert report.baseline.tasks_total == 1
    assert report.failure_taxonomy["hidden_invariant_broken"] == 1
    assert (output_dir / "baseline" / "summary.json").exists()
    assert list((output_dir / "candidates").glob("*.md"))
    assert (output_dir / "report.json").exists()
    assert (output_dir / "report.md").exists()
    assert report.rejected_changes
    assert not report.applied


def test_optimizer_apply_changes_target_only_when_candidate_accepted(tmp_path: Path) -> None:
    repo_dir = tmp_path / "repo"
    tasks_dir = tmp_path / "tasks"
    output_dir = tmp_path / "optimization"
    repo_dir.mkdir()
    tasks_dir.mkdir()
    target = repo_dir / "AGENTS.md"
    original = "# Repo Instructions\n"
    target.write_text(original, encoding="utf-8")
    (tasks_dir / "passing.yml").write_text(
        yaml.safe_dump(
            {
                "id": "passing",
                "title": "Passing task",
                "prompt": "Write the fake marker file.",
                "type": "bugfix",
                "difficulty": "easy",
                "visible_tests": [
                    "python -c \"from pathlib import Path; "
                    "assert Path('.agentdoctor_fake_result.txt').exists()\""
                ],
                "hidden_tests": [],
                "expected_files": [".agentdoctor_fake_result.txt"],
                "risk_expectations": {"max_risk_score": 80, "require_tests": False},
                "success": {
                    "visible_tests_pass": True,
                    "hidden_tests_pass": True,
                    "risk_below": 80,
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    report = optimize_instructions(
        root=repo_dir,
        tasks_path=tasks_dir,
        agent="command",
        agent_command=(
            f'"{sys.executable}" "'
            f'{Path("tests/fixtures/fake_agent.py").resolve()}" '
            "{prompt_file} {repo_dir}"
        ),
        output=output_dir,
        apply=True,
    )

    assert report.accepted_changes == []
    assert not report.applied
    assert target.read_text(encoding="utf-8") == original


def test_optimize_candidate_eval_hides_hidden_tests_and_filters_artifacts(
    tmp_path: Path,
) -> None:
    repo_dir = tmp_path / "repo"
    tasks_dir = tmp_path / "tasks"
    output_dir = tmp_path / "candidate"
    repo_dir.mkdir()
    tasks_dir.mkdir()
    (repo_dir / "AGENTS.md").write_text("# Repo Instructions\n", encoding="utf-8")
    (repo_dir / "src").mkdir()
    (repo_dir / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    hidden = repo_dir / ".agentdoctor" / "hidden"
    hidden.mkdir(parents=True)
    (hidden / "test_secret.py").write_text(
        "from pathlib import Path\n"
        "assert Path('.agentdoctor/hidden/test_secret.py').exists()\n",
        encoding="utf-8",
    )
    (repo_dir / "visible_check.py").write_text(
        "from pathlib import Path\nassert Path('src/app.py').read_text().endswith('2\\n')\n",
        encoding="utf-8",
    )
    agent = tmp_path / "agent.py"
    agent.write_text(
        "import pathlib, sys\n"
        "repo = pathlib.Path(sys.argv[2])\n"
        "run = pathlib.Path(sys.argv[3])\n"
        "run.joinpath('hidden_seen.txt').write_text(\n"
        "    str((repo / '.agentdoctor' / 'hidden').exists())\n"
        ")\n"
        "repo.joinpath('src/app.py').write_text('VALUE = 2\\n')\n",
        encoding="utf-8",
    )
    (tasks_dir / "hidden.yml").write_text(
        yaml.safe_dump(
            {
                "id": "hidden_candidate",
                "title": "Hidden candidate",
                "prompt": "Change VALUE to 2.",
                "type": "bugfix",
                "difficulty": "easy",
                "visible_tests": [f'"{sys.executable}" visible_check.py'],
                "hidden_tests": [f'"{sys.executable}" .agentdoctor/hidden/test_secret.py'],
                "expected_files": ["src/app.py"],
                "risk_expectations": {"max_risk_score": 80, "require_tests": False},
                "success": {
                    "visible_tests_pass": True,
                    "hidden_tests_pass": True,
                    "risk_below": 80,
                },
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    summary = evaluate_candidate(
        root=repo_dir,
        tasks_path=tasks_dir,
        agent="command",
        agent_command=f'"{sys.executable}" "{agent}" {{prompt_file}} {{repo_dir}} {{run_dir}}',
        target=Path("AGENTS.md"),
        candidate=InstructionCandidate(
            id="candidate",
            title="Candidate",
            failure_modes=("hidden_invariant_broken",),
            instruction="Keep fixes general.",
        ),
        output_dir=output_dir,
        config=load_config(repo_dir / "agentdoctor.yml"),
    )

    run_dir = output_dir / "eval" / "hidden_candidate"
    assert summary.tasks_passed == 1
    assert (run_dir / "hidden_seen.txt").read_text(encoding="utf-8") == "False"
    assert ".agentdoctor/hidden" not in (run_dir / "diff.patch").read_text(
        encoding="utf-8"
    )
    assert ".agentdoctor/hidden" not in (run_dir / "changed_files.txt").read_text(
        encoding="utf-8"
    )
