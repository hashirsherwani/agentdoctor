from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from agentdoctor.cli import UNTRACKED_DIFF_WARNING, app
from agentdoctor.diff.parser import parse_patch_text, untracked_files_as_added
from agentdoctor.models import ChangedFile, RiskLevel, RiskReport
from agentdoctor.risk.scorer import score_changed_files

RISKY_PATCH = """diff --git a/src/pkg/api.py b/src/pkg/api.py
index 1111111..2222222 100644
--- a/src/pkg/api.py
+++ b/src/pkg/api.py
@@ -1,4 +1,4 @@
-def greet(name: str) -> str:
-    if not name:
-        raise ValueError("name required")
+def greet(name: str, excited: bool = False) -> str:
+    except Exception:
+        return eval(name)
     return f"hi {name}"
diff --git a/src/pkg/generated/client.py b/src/pkg/generated/client.py
index 3333333..4444444 100644
--- a/src/pkg/generated/client.py
+++ b/src/pkg/generated/client.py
@@ -1 +1,2 @@
 VALUE = 1
+NEW_VALUE = 2
diff --git a/src/auth/session.py b/src/auth/session.py
index 5555555..6666666 100644
--- a/src/auth/session.py
+++ b/src/auth/session.py
@@ -1 +1,2 @@
 TOKEN_TTL = 60
+TOKEN_TTL = 120
"""


LOW_PATCH = """diff --git a/docs/usage.md b/docs/usage.md
index 1111111..2222222 100644
--- a/docs/usage.md
+++ b/docs/usage.md
@@ -1 +1,2 @@
 # Usage
+More details.
"""


def test_score_changed_files_flags_core_phase_four_signals() -> None:
    report = score_changed_files(parse_patch_text(RISKY_PATCH))
    reason_codes = {reason.code for reason in report.reasons}

    assert report.score >= 80
    assert report.level == "critical"
    assert "source-without-tests" in reason_codes
    assert "generated-file" in reason_codes
    assert "public-api" in reason_codes
    assert "auth-security-path" in reason_codes
    assert "python-public-function-signature" in reason_codes
    assert "python-eval-exec" in reason_codes
    assert "src/pkg/api.py" in report.risky_paths_touched


def test_score_changed_files_rewards_docs_only_patch() -> None:
    report = score_changed_files(parse_patch_text(LOW_PATCH))

    assert report.score == 0
    assert report.level == "low"
    assert report.reasons == []


def test_untracked_docs_file_scores_low(tmp_path: Path) -> None:
    docs_file = tmp_path / "docs" / "new.md"
    docs_file.parent.mkdir()
    docs_file.write_text("# New docs\nHelpful note.\n", encoding="utf-8")

    report = score_changed_files(untracked_files_as_added(["docs/new.md"], tmp_path))

    assert report.score == 0
    assert report.level == "low"
    assert report.changed_files[0].path == "docs/new.md"
    assert report.changed_files[0].status == "added"


def test_untracked_source_file_triggers_source_without_tests(tmp_path: Path) -> None:
    source_file = tmp_path / "src" / "pkg" / "feature.py"
    source_file.parent.mkdir(parents=True)
    source_file.write_text("def added() -> int:\n    return 1\n", encoding="utf-8")

    report = score_changed_files(untracked_files_as_added(["src/pkg/feature.py"], tmp_path))
    reason_codes = {reason.code for reason in report.reasons}

    assert report.score >= 15
    assert report.level == "low"
    assert "source-without-tests" in reason_codes


def test_risk_scoring_ignores_hidden_and_generated_artifacts(tmp_path: Path) -> None:
    hidden = tmp_path / ".agentdoctor" / "hidden" / "test_secret.py"
    hidden.parent.mkdir(parents=True)
    hidden.write_text("def test_secret():\n    assert True\n", encoding="utf-8")
    cache = tmp_path / "src" / "__pycache__" / "api.cpython-311.pyc"
    cache.parent.mkdir(parents=True)
    cache.write_bytes(b"cached")

    patch = """diff --git a/.agentdoctor/hidden/test_secret.py b/.agentdoctor/hidden/test_secret.py
deleted file mode 100644
index 1111111..0000000
--- a/.agentdoctor/hidden/test_secret.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_secret():
-    assert True
"""
    report = score_changed_files(parse_patch_text(patch))
    untracked_report = score_changed_files(
        untracked_files_as_added(
            [
                ".agentdoctor/hidden/test_secret.py",
                "src/__pycache__/api.cpython-311.pyc",
            ],
            tmp_path,
        )
    )

    assert report.changed_files == []
    assert report.patch_bloat_score == 0
    assert untracked_report.changed_files == []
    assert untracked_report.patch_bloat_score == 0


def test_risk_cli_patch_json_markdown_and_fail_on(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    patch_path = tmp_path / "risky.diff"
    patch_path.write_text(RISKY_PATCH, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    runner = CliRunner()

    json_result = runner.invoke(app, ["risk", "--patch", str(patch_path), "--format", "json"])
    markdown_result = runner.invoke(
        app,
        ["risk", "--patch", str(patch_path), "--format", "markdown"],
    )
    fail_never = runner.invoke(app, ["risk", "--patch", str(patch_path), "--fail-on", "never"])
    fail_high = runner.invoke(app, ["risk", "--patch", str(patch_path), "--fail-on", "high"])

    assert json_result.exit_code == 0
    payload = json.loads(json_result.stdout)
    assert payload["score"] >= 80
    assert any(reason["code"] == "generated-file" for reason in payload["reasons"])
    assert markdown_result.exit_code == 0
    assert "# AgentDoctor Risk Report" in markdown_result.stdout
    assert fail_never.exit_code == 0
    assert fail_high.exit_code == 1


def test_risk_cli_requires_one_input() -> None:
    result = CliRunner().invoke(app, ["risk"])

    assert result.exit_code == 2
    assert "Provide exactly one" in result.stdout


def test_risk_cli_warns_when_untracked_files_are_outside_diff(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def fake_score(*args: object, **kwargs: object) -> RiskReport:
        return RiskReport(score=0, level=RiskLevel.low, changed_files=[])

    monkeypatch.setattr("agentdoctor.cli.score_diff_range_with_config", fake_score)
    monkeypatch.setattr("agentdoctor.cli.list_untracked_files", lambda root: ["docs/new.md"])

    result = CliRunner().invoke(app, ["risk", "--diff", "HEAD", "--format", "markdown"])

    assert result.exit_code == 0
    assert UNTRACKED_DIFF_WARNING in result.stderr
    assert "Files changed: **0**" in result.stdout


def test_risk_cli_include_untracked_passes_option(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    calls: list[bool] = []

    def fake_score(*args: object, **kwargs: object) -> RiskReport:
        calls.append(bool(kwargs["include_untracked"]))
        return RiskReport(
            score=0,
            level=RiskLevel.low,
            changed_files=[ChangedFile(path="docs/new.md", status="added", additions=1)],
        )

    monkeypatch.setattr("agentdoctor.cli.score_diff_range_with_config", fake_score)
    monkeypatch.setattr("agentdoctor.cli.list_untracked_files", lambda root: ["docs/new.md"])

    result = CliRunner().invoke(
        app,
        ["risk", "--diff", "HEAD", "--include-untracked", "--format", "markdown"],
    )

    assert result.exit_code == 0
    assert calls == [True]
    assert UNTRACKED_DIFF_WARNING not in result.stderr
    assert "Files changed: **1**" in result.stdout
