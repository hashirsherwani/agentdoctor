"""Feature extraction for patch risk scoring."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from agentdoctor.config import RiskConfig, default_config
from agentdoctor.models import ChangedFile, ChangeStatus
from agentdoctor.scan.risk_paths import matches_pattern

SOURCE_SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".java"}
TEST_MARKERS = ("/test/", "/tests/", "test_", "_test.", ".spec.", ".test.")
DOC_SUFFIXES = {".md", ".mdx", ".rst", ".txt"}
DEPENDENCY_FILES = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "package.json",
    "Cargo.toml",
    "go.mod",
    "pom.xml",
}
LOCKFILES = {
    "poetry.lock",
    "uv.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "Cargo.lock",
    "go.sum",
}
SNAPSHOT_MARKERS = ("__snapshots__", ".snap")


@dataclass(frozen=True)
class DiffFeatures:
    """Computed file/path facts used by transparent risk rules."""

    files_changed: int
    additions: int
    deletions: int
    loc_changed: int
    source_files: list[str] = field(default_factory=list)
    test_files: list[str] = field(default_factory=list)
    docs_files: list[str] = field(default_factory=list)
    generated_files: list[str] = field(default_factory=list)
    public_api_files: list[str] = field(default_factory=list)
    ci_files: list[str] = field(default_factory=list)
    dependency_files: list[str] = field(default_factory=list)
    lockfiles: list[str] = field(default_factory=list)
    deleted_files: list[str] = field(default_factory=list)
    renamed_files: list[str] = field(default_factory=list)
    binary_files: list[str] = field(default_factory=list)
    snapshot_files: list[str] = field(default_factory=list)
    auth_security_files: list[str] = field(default_factory=list)
    payment_billing_files: list[str] = field(default_factory=list)
    migration_schema_files: list[str] = field(default_factory=list)
    infra_files: list[str] = field(default_factory=list)

    @property
    def source_changed(self) -> bool:
        return bool(self.source_files)

    @property
    def tests_changed(self) -> bool:
        return bool(self.test_files)

    @property
    def docs_changed(self) -> bool:
        return bool(self.docs_files)

    @property
    def only_tests_changed(self) -> bool:
        return (
            self.files_changed > 0
            and bool(self.test_files)
            and len(self.test_files) == self.files_changed
        )

    @property
    def only_docs_changed(self) -> bool:
        return (
            self.files_changed > 0
            and bool(self.docs_files)
            and len(self.docs_files) == self.files_changed
        )


def _is_test_path(path: str) -> bool:
    normalized_path = path.replace("\\", "/")
    normalized = f"/{normalized_path}"
    name = Path(path).name
    return any(marker in normalized for marker in TEST_MARKERS) or name.startswith("test_")


def _is_source_path(path: str) -> bool:
    return Path(path).suffix in SOURCE_SUFFIXES and not _is_test_path(path)


def _is_doc_path(path: str) -> bool:
    return Path(path).suffix.lower() in DOC_SUFFIXES or path.startswith("docs/")


def _matches_any(path: str, patterns: list[str]) -> bool:
    return any(matches_pattern(path, pattern) for pattern in patterns)


def _danger_bucket(path: str) -> str | None:
    lowered = path.lower()
    parts = lowered.replace("\\", "/").split("/")
    if {"auth", "security"} & set(parts):
        return "auth_security"
    if {"payment", "billing"} & set(parts):
        return "payment_billing"
    if {"migrations", "migration", "schema"} & set(parts):
        return "migration_schema"
    if (
        lowered.startswith("infra/")
        or lowered.startswith("terraform/")
        or lowered.startswith(".github/workflows/")
        or Path(path).name.startswith("Dockerfile")
        or Path(path).name.startswith("docker-compose")
    ):
        return "infra"
    return None


def extract_features(
    changed_files: list[ChangedFile],
    risk_config: RiskConfig | None = None,
) -> DiffFeatures:
    """Compute deterministic risk features from changed files."""

    config = risk_config or default_config().risk
    source_files: list[str] = []
    test_files: list[str] = []
    docs_files: list[str] = []
    generated_files: list[str] = []
    public_api_files: list[str] = []
    ci_files: list[str] = []
    dependency_files: list[str] = []
    lockfiles: list[str] = []
    deleted_files: list[str] = []
    renamed_files: list[str] = []
    binary_files: list[str] = []
    snapshot_files: list[str] = []
    auth_security_files: list[str] = []
    payment_billing_files: list[str] = []
    migration_schema_files: list[str] = []
    infra_files: list[str] = []

    for file in changed_files:
        path = file.path.replace("\\", "/")
        name = Path(path).name
        if _is_source_path(path):
            source_files.append(path)
        if _is_test_path(path):
            test_files.append(path)
        if _is_doc_path(path):
            docs_files.append(path)
        if _matches_any(path, config.generated_paths):
            generated_files.append(path)
        if _matches_any(path, config.public_api_paths):
            public_api_files.append(path)
        if path.startswith(".github/workflows/"):
            ci_files.append(path)
        if name in DEPENDENCY_FILES:
            dependency_files.append(path)
        if name in LOCKFILES:
            lockfiles.append(path)
        if file.status == ChangeStatus.deleted:
            deleted_files.append(path)
        if file.status == ChangeStatus.renamed:
            renamed_files.append(path)
        if file.is_binary or file.status == ChangeStatus.binary:
            binary_files.append(path)
        if any(marker in path for marker in SNAPSHOT_MARKERS):
            snapshot_files.append(path)
        bucket = _danger_bucket(path)
        if bucket == "auth_security":
            auth_security_files.append(path)
        elif bucket == "payment_billing":
            payment_billing_files.append(path)
        elif bucket == "migration_schema":
            migration_schema_files.append(path)
        elif bucket == "infra":
            infra_files.append(path)

    additions = sum(file.additions for file in changed_files)
    deletions = sum(file.deletions for file in changed_files)
    return DiffFeatures(
        files_changed=len(changed_files),
        additions=additions,
        deletions=deletions,
        loc_changed=additions + deletions,
        source_files=sorted(set(source_files)),
        test_files=sorted(set(test_files)),
        docs_files=sorted(set(docs_files)),
        generated_files=sorted(set(generated_files)),
        public_api_files=sorted(set(public_api_files)),
        ci_files=sorted(set(ci_files)),
        dependency_files=sorted(set(dependency_files)),
        lockfiles=sorted(set(lockfiles)),
        deleted_files=sorted(set(deleted_files)),
        renamed_files=sorted(set(renamed_files)),
        binary_files=sorted(set(binary_files)),
        snapshot_files=sorted(set(snapshot_files)),
        auth_security_files=sorted(set(auth_security_files)),
        payment_billing_files=sorted(set(payment_billing_files)),
        migration_schema_files=sorted(set(migration_schema_files)),
        infra_files=sorted(set(infra_files)),
    )
