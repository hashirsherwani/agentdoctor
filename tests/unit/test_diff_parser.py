from __future__ import annotations

from pathlib import Path

from agentdoctor.diff.features import extract_features
from agentdoctor.diff.parser import filter_patch_text, parse_patch_text, read_patch_file
from agentdoctor.models import ChangeStatus

PATCH = """diff --git a/src/pkg/api.py b/src/pkg/api.py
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
diff --git a/tests/test_api.py b/tests/test_api.py
deleted file mode 100644
index 5555555..0000000
--- a/tests/test_api.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_greet():
-    assert True
"""


def test_parse_patch_text_extracts_changed_files() -> None:
    files = parse_patch_text(PATCH)

    assert [file.path for file in files] == [
        "src/pkg/api.py",
        "src/pkg/generated/client.py",
        "tests/test_api.py",
    ]
    assert files[0].status == ChangeStatus.modified
    assert files[0].additions == 3
    assert files[0].deletions == 3
    assert files[2].status == ChangeStatus.deleted


def test_read_patch_file_and_extract_features(tmp_path: Path) -> None:
    patch_path = tmp_path / "change.diff"
    patch_path.write_text(PATCH, encoding="utf-8")

    features = extract_features(read_patch_file(patch_path))

    assert features.files_changed == 3
    assert "src/pkg/api.py" in features.public_api_files
    assert "src/pkg/generated/client.py" in features.generated_files
    assert "tests/test_api.py" in features.test_files
    assert "tests/test_api.py" in features.deleted_files


def test_patch_parser_and_filter_ignore_eval_artifacts() -> None:
    patch = (
        PATCH
        + "diff --git a/.agentdoctor/hidden/test_secret.py "
        "b/.agentdoctor/hidden/test_secret.py\n"
        """deleted file mode 100644
index 7777777..0000000
--- a/.agentdoctor/hidden/test_secret.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_secret():
-    assert True
diff --git a/.agentdoctor/runs/latest/result.json b/.agentdoctor/runs/latest/result.json
new file mode 100644
index 0000000..8888888
--- /dev/null
+++ b/.agentdoctor/runs/latest/result.json
@@ -0,0 +1 @@
+{}
diff --git a/pkg/__pycache__/api.cpython-311.pyc b/pkg/__pycache__/api.cpython-311.pyc
new file mode 100644
index 0000000..9999999
--- /dev/null
+++ b/pkg/__pycache__/api.cpython-311.pyc
@@ -0,0 +1 @@
+cache
"""
    )

    filtered = filter_patch_text(patch)
    files = parse_patch_text(patch)

    assert [file.path for file in files] == [
        "src/pkg/api.py",
        "src/pkg/generated/client.py",
        "tests/test_api.py",
    ]
    assert ".agentdoctor/hidden" not in filtered
    assert ".agentdoctor/runs" not in filtered
    assert "__pycache__" not in filtered
