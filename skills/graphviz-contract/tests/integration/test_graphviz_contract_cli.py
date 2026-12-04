"""The contract commands read real Git staging areas and report through their exit status."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml
from diagrams_typing import INDEX_PATH

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "graphviz_contract.py"
DOT_PATH = "docs/graphviz-contracts/dot/api-request-flow.dot"


class GitProject:
    """A throwaway Git repository that tests fill with files."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.com")

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def write(self, name: str, content: Any = "") -> None:
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content if isinstance(content, str) else yaml.safe_dump(content, sort_keys=False))

    def read_index(self) -> dict[str, Any]:
        return yaml.safe_load((self.root / INDEX_PATH).read_text())

    def stage_index(self, content: dict[str, Any]) -> None:
        self.write(INDEX_PATH, content)
        self.git("add", INDEX_PATH)

    def run(self, *arguments: str, expected: int) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), *arguments], cwd=self.root, capture_output=True, text=True
        )
        assert result.returncode == expected, result.stderr
        return result

    def refresh(self, name: str = "api-request-flow") -> None:
        self.run("checkpoint", name, expected=0)
        self.git("add", INDEX_PATH)

    def install_hook(self) -> None:
        hook = self.root / ".git/hooks/pre-commit"
        hook.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{SCRIPT}" check\n')
        hook.chmod(0o755)

    def commit(self, message: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "commit", "-m", message], cwd=self.root, capture_output=True, text=True)


@pytest.fixture
def project(tmp_path: Path, index_content: dict[str, Any]) -> GitProject:
    """A committed repository whose staged files pass every check."""
    project = GitProject(tmp_path)
    project.write("src/api/a.py", "original\n")
    project.write("src/config.py", "config\n")
    project.write(DOT_PATH, "digraph {}\n")
    project.write(INDEX_PATH, index_content)
    project.git("add", ".")
    project.refresh()
    project.git("commit", "-qm", "initial")
    return project


def test_initial_project_passes(project: GitProject) -> None:
    assert "1 checked" in project.run("check", expected=0).stdout


def test_checkpoint_writes_canonical_index(project: GitProject, index_content: dict[str, Any]) -> None:
    written = project.read_index()
    assert list(written) == ["about", "diagrams"]
    assert list(written["diagrams"][0]) == ["name", "description", "paths", "checkpoint"]
    assert written["diagrams"][0]["checkpoint"].startswith("sha256:")
    assert written["about"] == index_content["about"]


def test_checkpoint_keeps_existing_checkpoints_valid(project: GitProject) -> None:
    content = project.read_index()
    content["diagrams"][0]["description"] = "Reworded description."
    project.stage_index(content)
    project.run("check", expected=0)


def test_long_description_fails_check_and_names_diagram(project: GitProject) -> None:
    content = project.read_index()
    content["diagrams"][0]["description"] = "x" * 201
    project.stage_index(content)
    result = project.run("check", expected=1)
    assert f"{INDEX_PATH}: diagrams.api-request-flow.description: String should have at most 200" in result.stderr


def test_invalid_name_fails_check_and_blocks_hook(project: GitProject) -> None:
    project.install_hook()
    content = project.read_index()
    content["diagrams"][0]["name"] = "Bad_Name"
    project.stage_index(content)
    project.git("mv", DOT_PATH, "docs/graphviz-contracts/dot/Bad_Name.dot")
    result = project.commit("rename")
    assert result.returncode != 0
    assert "invalid diagram name" in result.stderr
    content["diagrams"][0]["name"] = "system-overview"
    project.stage_index(content)
    project.git("mv", "docs/graphviz-contracts/dot/Bad_Name.dot", "docs/graphviz-contracts/dot/system-overview.dot")
    project.git("commit", "-qm", "rename")


def test_index_entries_must_match_dot_sources(project: GitProject) -> None:
    project.write("docs/graphviz-contracts/dot/system-overview.dot", "digraph {}\n")
    project.git("add", ".")
    project.git("rm", "-q", DOT_PATH)
    result = project.run("check", expected=1)
    assert f"system-overview: DOT source has no entry in {INDEX_PATH}" in result.stderr
    assert "api-request-flow: missing DOT source" in result.stderr


@pytest.mark.parametrize("filename", ["dot/Bad_Name.dot", "dot/nested/api-flow.dot"])
def test_checks_orphaned_and_nested_dot_names(project: GitProject, filename: str) -> None:
    project.write("docs/graphviz-contracts/" + filename, "draft")
    project.git("add", ".")
    assert "invalid diagram name" in project.run("check", expected=1).stderr


def test_rejects_uppercase_extensions(project: GitProject) -> None:
    project.git("mv", DOT_PATH, "docs/graphviz-contracts/dot/api-request-flow.DOT")
    assert "use lowercase .dot extension" in project.run("check", expected=1).stderr


def test_missing_index_fails_check_and_blocks_other_commands(project: GitProject) -> None:
    project.git("rm", "-q", INDEX_PATH)
    assert f"{INDEX_PATH}: missing" in project.run("check", expected=1).stderr
    project.run("find", "src/api/a.py", expected=2)


@pytest.mark.parametrize(
    "contents, message",
    [
        ("", "Input should be a valid dictionary"),
        ("diagrams: [\n", "invalid YAML at line"),
        ("about: x\nabout: y\n", "repeated key 'about'"),
    ],
)
def test_malformed_index_is_reported(project: GitProject, contents: str, message: str) -> None:
    project.write(INDEX_PATH, contents)
    project.git("add", INDEX_PATH)
    assert message in project.run("check", expected=1).stderr


def test_index_reads_staging_area_not_working_tree(project: GitProject) -> None:
    project.write(INDEX_PATH, "not: [valid\n")
    project.run("check", expected=0)
    project.git("add", INDEX_PATH)
    project.run("check", expected=1)


def test_uses_staged_content_and_requires_checkpoint_to_be_staged(project: GitProject) -> None:
    project.write("src/api/a.py", "staged\n")
    project.git("add", "src/api/a.py")
    project.write("src/api/a.py", "unstaged\n")
    project.run("check", expected=1)
    project.run("checkpoint", "api-request-flow", expected=0)
    project.run("check", expected=1)
    project.git("add", INDEX_PATH)
    project.run("check", expected=0)
    project.git("add", "src/api/a.py")
    project.run("check", expected=1)


def test_directory_add_delete_and_rename_are_matched(project: GitProject) -> None:
    project.git("mv", "src/api/a.py", "src/api/b.py")
    result = project.run("find", "--staged", expected=0)
    assert json.loads(result.stdout) == {"api-request-flow": ["src/api/a.py", "src/api/b.py"]}
    project.run("check", expected=1)
    project.refresh()
    project.run("check", expected=0)
    project.git("rm", "-q", "-f", "src/api/b.py")
    project.run("check", expected=1)


def test_explicit_paths_directory_boundaries_and_untracked_files(project: GitProject) -> None:
    result = project.run("find", "src/api/new.py", "src/apix/other.py", expected=0)
    assert json.loads(result.stdout) == {"api-request-flow": ["src/api/new.py"]}
    project.write("src/api/new.py", "new\n")
    project.run("check", expected=0)
    project.git("add", "src/api/new.py")
    project.run("check", expected=1)


def test_rejects_unstaged_index_changes_and_unknown_diagrams(project: GitProject) -> None:
    project.run("checkpoint", "missing-diagram", expected=2)
    content = project.read_index()
    content["diagrams"][0]["paths"] = ["src/"]
    project.write(INDEX_PATH, content)
    assert "stage its working changes" in project.run("checkpoint", "api-request-flow", expected=2).stderr


def test_path_changes_require_new_checkpoint(project: GitProject) -> None:
    project.write("src/other/a.ts", "source\n")
    project.git("add", "src/other/a.ts")
    content = project.read_index()
    content["diagrams"][0]["paths"].append("src/other/")
    project.stage_index(content)
    project.run("check", expected=1)
    project.refresh()
    project.run("check", expected=0)


def test_missing_checkpoint_fails_check(project: GitProject) -> None:
    content = project.read_index()
    del content["diagrams"][0]["checkpoint"]
    project.stage_index(content)
    assert "api-request-flow: missing checkpoint" in project.run("check", expected=1).stderr


def test_hook_blocks_until_checkpoint_is_staged(project: GitProject) -> None:
    project.install_hook()
    project.write("src/api/a.py", "changed\n")
    project.git("add", "src/api/a.py")
    result = project.commit("change")
    assert result.returncode != 0
    assert "api-request-flow: covered staged files changed" in result.stderr
    project.refresh()
    project.git("commit", "-qm", "change")


def test_ignores_png_renders(project: GitProject) -> None:
    project.write("docs/graphviz-contracts/png/Bad_Name.png", "rendered\n")
    project.git("add", "-f", "docs/graphviz-contracts/png/Bad_Name.png")
    project.run("check", expected=0)


def test_detects_coverage_paths_without_staged_files(project: GitProject) -> None:
    content = project.read_index()
    content["diagrams"][0]["paths"] = ["src/missing.ts", "src/empty/"]
    project.stage_index(content)
    project.refresh()
    result = project.run("check", expected=1)
    assert "coverage path matches no staged files: src/missing.ts" in result.stderr
    assert "coverage path matches no staged files: src/empty/" in result.stderr


def test_dot_source_deletion_reads_staging_area(project: GitProject) -> None:
    (project.root / DOT_PATH).unlink()
    project.run("check", expected=0)
    project.git("add", "-u")
    assert "api-request-flow: missing DOT source" in project.run("check", expected=1).stderr
