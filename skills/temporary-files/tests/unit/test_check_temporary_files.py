"""Each check reports the problem it exists to catch, and nothing else."""

from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from check_temporary_files import Problem, TemporaryFilesChecker


class FixedFileSource:
    """Stands in for Git by reporting exactly the files a test names."""

    def __init__(self, tracked: Sequence[str] = (), staged: Sequence[str] = ()) -> None:
        self._tracked = [PurePosixPath(name) for name in tracked]
        self._staged = [PurePosixPath(name) for name in staged]

    def tracked_files(self) -> Sequence[PurePosixPath]:
        return self._tracked

    def staged_changes(self) -> Sequence[PurePosixPath]:
        return self._staged


def checker(
    root: Path,
    config: dict[str, Any] | str | None = None,
    gitignore: str | None = None,
    tracked: Sequence[str] = (),
    staged: Sequence[str] = (),
) -> TemporaryFilesChecker:
    """Build a checker over a repository holding the given `temporary_files.yml` and `.gitignore`."""
    if config is not None:
        text = config if isinstance(config, str) else yaml.safe_dump(config)
        (root / "temporary_files.yml").write_text(text)
    if gitignore is not None:
        (root / ".gitignore").write_text(gitignore)
    return TemporaryFilesChecker(root=root, files=FixedFileSource(tracked, staged))


def paths(problems: list[Problem]) -> list[str]:
    return [str(problem.path) for problem in problems]


def test_committed_document_outside_every_list_is_reported(tmp_path: Path) -> None:
    problems = checker(tmp_path, tracked=["src/app.py", "docs/plan.md", "notes.txt", "site/page.mdx"]).check()

    assert paths(problems) == ["docs/plan.md", "site/page.mdx"]


def test_document_extension_is_matched_in_any_letter_case(tmp_path: Path) -> None:
    problems = checker(tmp_path, tracked=["PLAN.MD"]).check()

    assert paths(problems) == ["PLAN.MD"]


def test_approved_documents_pass(tmp_path: Path) -> None:
    config = {"approved_docs": ["README.md", "docs/api/*.md", ".agents/"]}
    tracked = [
        "README.md",
        "docs/api/users.md",
        ".agents/skills/readme/SKILL.md",
    ]

    assert checker(tmp_path, config, tracked=tracked).check() == []


def test_pattern_does_not_allow_documents_beyond_what_it_names(tmp_path: Path) -> None:
    config = {"approved_docs": ["docs/api/*.md"]}

    problems = checker(tmp_path, config, tracked=["docs/api/users.md", "docs/guide.md", "README.md"]).check()

    assert paths(problems) == ["docs/guide.md", "README.md"]


def test_no_document_is_approved_without_an_entry(tmp_path: Path) -> None:
    tracked = ["LICENSE.md", "AGENTS.md", "src/prompts/extraction.md"]

    assert paths(checker(tmp_path, tracked=tracked).check()) == tracked


def test_temporary_place_missing_from_gitignore_is_reported(tmp_path: Path) -> None:
    config = {"temporary": [".scratch/", "runs/**/*.md"]}

    problems = checker(tmp_path, config, gitignore=".venv/\n.scratch/\n").check()

    assert paths(problems) == ["temporary_files.yml"]
    assert "`runs/**/*.md`" in problems[0].message


def test_temporary_places_listed_in_gitignore_pass(tmp_path: Path) -> None:
    config = {"temporary": [".scratch/", "runs/**/*.md"]}

    assert checker(tmp_path, config, gitignore="# notes\n.scratch/\n  runs/**/*.md  \n").check() == []


def test_temporary_place_without_any_gitignore_is_reported(tmp_path: Path) -> None:
    problems = checker(tmp_path, {"temporary": [".scratch/"]}).check()

    assert paths(problems) == ["temporary_files.yml"]


def test_invalid_documents_file_is_reported_by_both_checks(tmp_path: Path) -> None:
    broken = checker(tmp_path, {"approved_docs": ["**/*.md"]}, tracked=["notes.md"], staged=["notes.md"])

    assert paths(broken.check()) == ["temporary_files.yml"]
    assert paths(broken.locked()) == ["temporary_files.yml"]


def test_repeated_key_in_documents_file_is_reported(tmp_path: Path) -> None:
    problems = checker(tmp_path, "approved_docs: [README.md]\napproved_docs: [docs/]\n").check()

    assert paths(problems) == ["temporary_files.yml"]
    assert "repeated key 'approved_docs'" in problems[0].message


def test_empty_documents_file_means_empty_lists(tmp_path: Path) -> None:
    problems = checker(tmp_path, "", tracked=["README.md"]).check()

    assert paths(problems) == ["README.md"]


def test_staged_change_to_an_approved_document_is_locked(tmp_path: Path) -> None:
    config = {"approved_docs": ["README.md", "docs/api/*.md"]}

    problems = checker(tmp_path, config, staged=["README.md", "docs/api/users.md", "src/app.py"]).locked()

    assert paths(problems) == ["README.md", "docs/api/users.md"]
    assert "SKIP=approved-docs-locked" in problems[0].message


def test_staged_change_to_documents_file_is_locked(tmp_path: Path) -> None:
    problems = checker(
        tmp_path, {"approved_docs": ["README.md"]}, staged=["temporary_files.yml", "src/app.py"]
    ).locked()

    assert paths(problems) == ["temporary_files.yml"]


def test_staged_changes_outside_the_approved_list_are_not_locked(tmp_path: Path) -> None:
    config = {"approved_docs": ["README.md"]}

    problems = checker(tmp_path, config, staged=["src/app.py", "notes.md"]).locked()

    assert problems == []


def test_approved_folder_locks_only_its_documents(tmp_path: Path) -> None:
    problems = checker(tmp_path, {"approved_docs": ["docs/"]}, staged=["docs/guide.md", "docs/diagram.png"]).locked()

    assert paths(problems) == ["docs/guide.md"]
