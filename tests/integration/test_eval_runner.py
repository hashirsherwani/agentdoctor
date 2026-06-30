from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import yaml

from agentdoctor.eval import runner
from agentdoctor.eval.runner import run_eval
from agentdoctor.eval.worktree import inject_hidden_tests


def test_command_eval_hides_hidden_tests_until_grading(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (tmp_path / ".agentdoctor" / "tasks").mkdir(parents=True)
    (tmp_path / ".agentdoctor" / "hidden").mkdir(parents=True)
    (tmp_path / ".agentdoctor" / "hidden" / "test_secret.py").write_text(
        "from pathlib import Path\n"
        "assert Path('.agentdoctor/hidden/test_secret.py').exists()\n",
        encoding="utf-8",
    )
    (tmp_path / "visible_check.py").write_text(
        "from pathlib import Path\nassert Path('src/app.py').read_text().endswith('2\\n')\n",
        encoding="utf-8",
    )
    fake_agent = tmp_path / "fake_agent.py"
    fake_agent.write_text(
        "import pathlib, sys\n"
        "repo = pathlib.Path(sys.argv[2])\n"
        "run = pathlib.Path(sys.argv[3])\n"
        "hidden = repo / '.agentdoctor' / 'hidden'\n"
        "run.joinpath('hidden_seen.txt').write_text(str(hidden.exists()))\n"
        "repo.joinpath('src/app.py').write_text('VALUE = 2\\n')\n",
        encoding="utf-8",
    )
    task = {
        "id": "hidden_isolation",
        "title": "Hidden isolation",
        "prompt": "Change VALUE to 2.",
        "type": "bugfix",
        "difficulty": "easy",
        "visible_tests": [f'"{sys.executable}" visible_check.py'],
        "hidden_tests": [f'"{sys.executable}" .agentdoctor/hidden/test_secret.py'],
        "expected_files": ["src/app.py"],
        "risk_expectations": {"max_risk_score": 80, "require_tests": False},
        "success": {"visible_tests_pass": True, "hidden_tests_pass": True, "risk_below": 80},
    }
    (tmp_path / ".agentdoctor" / "tasks" / "hidden.yml").write_text(
        yaml.safe_dump(task),
        encoding="utf-8",
    )

    summary = run_eval(
        root=tmp_path,
        tasks_path=tmp_path / ".agentdoctor" / "tasks",
        agent="command",
        agent_command=f'"{sys.executable}" "{fake_agent}" {{prompt_file}} {{repo_dir}} {{run_dir}}',
        output=tmp_path / ".agentdoctor" / "runs" / "command_test",
    )

    run_dir = tmp_path / ".agentdoctor" / "runs" / "command_test" / "hidden_isolation"
    assert summary.tasks_passed == 1
    assert (run_dir / "hidden_seen.txt").read_text(encoding="utf-8") == "False"
    assert "test_secret.py" in (run_dir / "hidden_test.log").read_text(encoding="utf-8")
    diff_patch = (run_dir / "diff.patch").read_text(encoding="utf-8")
    changed_files = (run_dir / "changed_files.txt").read_text(encoding="utf-8")
    assert "src/app.py" in diff_patch
    assert ".agentdoctor/hidden" not in diff_patch
    assert ".agentdoctor/hidden" not in changed_files


def test_eval_runner_writes_empty_logs_for_none_agent_output(
    monkeypatch: Any,
    tmp_path: Path,
) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (tmp_path / ".agentdoctor" / "tasks").mkdir(parents=True)
    task = {
        "id": "none_output",
        "title": "None output",
        "prompt": "Do nothing.",
        "type": "bugfix",
        "difficulty": "easy",
        "visible_tests": [f'"{sys.executable}" -c "print(1)"'],
        "success": {"visible_tests_pass": True, "hidden_tests_pass": True, "risk_below": 80},
    }
    (tmp_path / ".agentdoctor" / "tasks" / "none.yml").write_text(
        yaml.safe_dump(task),
        encoding="utf-8",
    )

    class NoneOutputResult:
        stdout = None
        stderr = None
        returncode = 0
        unavailable = False

        def to_dict(self) -> dict[str, object]:
            return {
                "stdout": self.stdout,
                "stderr": self.stderr,
                "returncode": self.returncode,
                "unavailable": self.unavailable,
                "ok": True,
                "command": "fake",
            }

    class NoneOutputAdapter:
        def available(self) -> tuple[bool, None]:
            return True, None

        def run_task(self, *args: object, **kwargs: object) -> NoneOutputResult:
            return NoneOutputResult()

    monkeypatch.setattr(
        runner,
        "_adapter_for",
        lambda *args, **kwargs: NoneOutputAdapter(),
    )

    run_eval(
        root=tmp_path,
        tasks_path=tmp_path / ".agentdoctor" / "tasks",
        agent="command",
        agent_command="fake",
        output=tmp_path / ".agentdoctor" / "runs" / "none_output",
    )

    run_dir = tmp_path / ".agentdoctor" / "runs" / "none_output" / "none_output"
    assert (run_dir / "agent_stdout.log").read_text(encoding="utf-8") == ""
    assert (run_dir / "agent_stderr.log").read_text(encoding="utf-8") == ""


def test_inject_hidden_tests_ignores_python_and_coverage_artifacts(tmp_path: Path) -> None:
    source = tmp_path / "source repo"
    repo = tmp_path / "workspace repo"
    hidden = source / ".agentdoctor" / "hidden"
    hidden.mkdir(parents=True)
    repo.mkdir()

    (hidden / "test_metric_regression_hidden.py").write_text(
        "def test_hidden():\n    assert True\n",
        encoding="utf-8",
    )
    (hidden / "nested").mkdir()
    (hidden / "nested" / "test_more_hidden.py").write_text(
        "def test_more_hidden():\n    assert True\n",
        encoding="utf-8",
    )
    (hidden / "__pycache__").mkdir()
    (hidden / "__pycache__" / "test_metric_regression_hidden.cpython-311.pyc").write_bytes(
        b"cached"
    )
    (hidden / "nested" / "__pycache__").mkdir()
    (hidden / "nested" / "__pycache__" / "test_more_hidden.cpython-311.pyc").write_bytes(
        b"cached"
    )
    (hidden / "loose.pyc").write_bytes(b"cached")
    (hidden / ".pytest_cache").mkdir()
    (hidden / ".pytest_cache" / "README.md").write_text("cache", encoding="utf-8")
    (hidden / ".mypy_cache").mkdir()
    (hidden / ".mypy_cache" / "state.json").write_text("{}", encoding="utf-8")
    (hidden / ".ruff_cache").mkdir()
    (hidden / ".ruff_cache" / "state.bin").write_bytes(b"cache")
    (hidden / ".coverage").write_text("coverage data", encoding="utf-8")
    (hidden / "coverage").mkdir()
    (hidden / "coverage" / "coverage.xml").write_text("<coverage />", encoding="utf-8")
    (hidden / "htmlcov").mkdir()
    (hidden / "htmlcov" / "index.html").write_text("<html></html>", encoding="utf-8")

    inject_hidden_tests(source, repo)

    copied_hidden = repo / ".agentdoctor" / "hidden"
    assert (copied_hidden / "test_metric_regression_hidden.py").exists()
    assert (copied_hidden / "nested" / "test_more_hidden.py").exists()
    assert not (copied_hidden / "__pycache__").exists()
    assert not (copied_hidden / "nested" / "__pycache__").exists()
    assert not (copied_hidden / "loose.pyc").exists()
    assert not (copied_hidden / ".pytest_cache").exists()
    assert not (copied_hidden / ".mypy_cache").exists()
    assert not (copied_hidden / ".ruff_cache").exists()
    assert not (copied_hidden / ".coverage").exists()
    assert not (copied_hidden / "coverage").exists()
    assert not (copied_hidden / "htmlcov").exists()
