"""The check script reads real Git repositories and reports through its exit status."""

import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_readmes.py"


class GitProject:
    """A throwaway Git repository that tests fill with files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def write(self, name: str, content: Any = "") -> None:
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content if isinstance(content, str) else yaml.safe_dump(content))

    def check(self, *arguments: str, directory: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), *arguments], cwd=directory or self.root, capture_output=True, text=True
        )


@pytest.fixture
def project(tmp_path: Path, main_content: dict[str, Any]) -> GitProject:
    """A repository whose staged files pass every check."""
    project = GitProject(tmp_path)
    project.write("README.yml", main_content)
    project.write("infrastructure/main.tf")
    project.git("add", ".")
    return project


def test_valid_repository_exits_cleanly(project: GitProject) -> None:
    result = project.check()

    assert result.returncode == 0
    assert result.stderr == ""


def test_problems_are_printed_one_per_line_and_fail_the_check(project: GitProject) -> None:
    project.write("docs/README.yaml", {"about": {"description": "A sub-project."}})
    project.write("services/web/README.yml", {"about": {"description": "A sub-project.", "status": "beta"}})
    project.git("add", ".")

    result = project.check()

    assert result.returncode == 1
    assert result.stderr.splitlines() == [
        "services/web/README.yml: about.status: Extra inputs are not permitted",
        "docs/README.yaml: rename to README.yml; a readme under any other spelling is not checked",
    ]


def test_markdown_readme_beside_the_yaml_readme_passes(project: GitProject) -> None:
    project.write("README.md", "# Landing page")
    project.git("add", ".")

    assert project.check().returncode == 0


def test_files_git_does_not_track_are_ignored(project: GitProject) -> None:
    project.write(".gitignore", "vendor/\n")
    project.write("vendor/package/README.yaml", "not a readme")
    project.write("notes/README.yaml", "not staged")
    project.git("add", ".gitignore")

    assert project.check().returncode == 0


def test_tracked_file_deleted_from_disk_is_ignored(project: GitProject) -> None:
    project.write("docs/README.yaml", "about: {}")
    project.git("add", ".")
    (project.root / "docs/README.yaml").unlink()

    assert project.check().returncode == 0


def test_repository_root_is_found_from_a_sub_directory(project: GitProject) -> None:
    result = project.check(directory=project.root / "infrastructure")

    assert result.returncode == 0


def test_root_can_be_given_explicitly(project: GitProject, tmp_path_factory: pytest.TempPathFactory) -> None:
    elsewhere = tmp_path_factory.mktemp("elsewhere")

    result = project.check("--root", str(project.root), directory=elsewhere)

    assert result.returncode == 0
