"""The check script reads real Git repositories and reports through its exit status."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_temporary_files.py"


class GitProject:
    """A throwaway Git repository that tests fill with files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def write(self, name: str, content: str = "") -> None:
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def run(self, *arguments: str, directory: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments], cwd=directory or self.root, capture_output=True, text=True
        )


@pytest.fixture
def project(tmp_path: Path) -> GitProject:
    """A committed repository that passes both checks."""
    project = GitProject(tmp_path)
    project.write("temporary_files.yml", "approved_docs:\n  - README.md\ntemporary:\n  - .scratch/\n")
    project.write(".gitignore", ".scratch/\n")
    project.write("README.md", "# Project")
    project.write("src/app.py")
    project.git("add", ".")
    project.git("commit", "-qm", "initial")
    return project


def test_valid_repository_passes_both_checks(project: GitProject) -> None:
    for mode in ("check", "locked"):
        result = project.run(mode)

        assert result.returncode == 0
        assert result.stderr == ""


def test_staged_document_outside_the_lists_fails_the_check(project: GitProject) -> None:
    project.write("docs/plan.md", "# Plan")
    project.git("add", ".")

    result = project.run("check")

    assert result.returncode == 1
    assert result.stderr.splitlines() == [
        "docs/plan.md: not approved for commits; keep it in a temporary place, "
        "or ask the user to approve it in temporary_files.yml"
    ]


def test_notes_in_a_temporary_place_are_never_seen(project: GitProject) -> None:
    project.write(".scratch/plan.md", "# Plan")
    project.git("add", ".")
    project.write("docs/untracked-notes.md", "# Not staged")

    assert project.run("check").returncode == 0


def test_temporary_place_removed_from_gitignore_fails_the_check(project: GitProject) -> None:
    project.write(".gitignore", ".venv/\n")

    result = project.run("check")

    assert result.returncode == 1
    assert result.stderr.splitlines() == [
        "temporary_files.yml: temporary: `.scratch/` must also be a line in .gitignore"
    ]


def test_staged_edit_to_an_approved_document_is_locked(project: GitProject) -> None:
    project.write("README.md", "# Project, edited")
    project.write("src/app.py", "print()")
    project.git("add", ".")

    result = project.run("locked")

    assert result.returncode == 1
    assert result.stderr.splitlines() == [
        "README.md: locked; commit with SKIP=approved-docs-locked only if the user explicitly authorized this change"
    ]


def test_staged_deletion_of_an_approved_document_is_locked(project: GitProject) -> None:
    project.git("rm", "-q", "README.md")

    result = project.run("locked")

    assert result.returncode == 1
    assert result.stderr.startswith("README.md: locked")


def test_staged_edit_to_the_documents_file_is_locked(project: GitProject) -> None:
    project.write("temporary_files.yml", "approved_docs:\n  - README.md\n  - docs/\n")
    project.git("add", ".")

    result = project.run("locked")

    assert result.returncode == 1
    assert result.stderr.startswith("temporary_files.yml: locked")


def test_unstaged_edit_to_an_approved_document_is_not_locked(project: GitProject) -> None:
    project.write("README.md", "# Project, edited but not staged")

    assert project.run("locked").returncode == 0


def test_repository_root_is_found_from_a_sub_directory(project: GitProject) -> None:
    assert project.run("check", directory=project.root / "src").returncode == 0


def test_repository_without_a_documents_file_gates_every_document(tmp_path: Path) -> None:
    project = GitProject(tmp_path)
    project.write("README.md", "# Project")
    project.git("add", ".")

    result = project.run("check")

    assert result.returncode == 1
    assert result.stderr.startswith("README.md: not approved for commits")
