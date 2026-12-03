#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic>=2.11,<3", "pyyaml>=6,<7", "pathspec>=0.12,<2"]
# ///
"""Keep documentation gated: check committed documents against `temporary_files.yml`.

`check` reports committed documents the user has not approved, and temporary places Git does not ignore.
`locked` reports staged changes to approved documents and to `temporary_files.yml` itself.
Both exit with status 1 and print one line per problem when anything is found.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Protocol

import yaml
from pathspec import GitIgnoreSpec
from pydantic import ValidationError
from temporary_files_typing import CONFIG_NAME, DOCUMENT_SUFFIXES, TemporaryFilesConfig

CONFIG_PATH = PurePosixPath(CONFIG_NAME)
GITIGNORE_PATH = PurePosixPath(".gitignore")
LOCK_HOOK_ID = "approved-docs-locked"


@dataclass(frozen=True)
class Problem:
    """One failed check, tied to the file that caused it."""

    path: PurePosixPath
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


class InvalidTemporaryFilesConfig(Exception):
    """`temporary_files.yml` could not be parsed or validated."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__("; ".join(str(problem) for problem in problems))
        self.problems = tuple(problems)


class FileSource(Protocol):
    """Source of the file lists that the checks look at."""

    def tracked_files(self) -> Sequence[PurePosixPath]:
        """Return the files Git tracks or has staged, relative to the repository root."""
        ...

    def staged_changes(self) -> Sequence[PurePosixPath]:
        """Return the files added, changed, or deleted in the commit being made."""
        ...


class GitFileSource:
    """Reads file lists from Git."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def tracked_files(self) -> Sequence[PurePosixPath]:
        """Return the files Git tracks or has staged, skipping any that are gone from disk."""
        return [path for path in self._list("ls-files", "--cached", "-z") if (self._root / path).is_file()]

    def staged_changes(self) -> Sequence[PurePosixPath]:
        """Return the files added, changed, or deleted in the commit being made."""
        return self._list("diff", "--cached", "--name-only", "--no-renames", "-z")

    def _list(self, *arguments: str) -> list[PurePosixPath]:
        output = subprocess.run(["git", *arguments], cwd=self._root, check=True, capture_output=True, text=True).stdout
        return [PurePosixPath(name) for name in output.split("\0") if name]


class UniqueKeyLoader(yaml.SafeLoader):
    """YAML loader that rejects a mapping with the same key written twice."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        """Build a mapping, failing on the first repeated key."""
        seen: set[Hashable] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"repeated key {key!r}", key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


class TemporaryFilesConfigLoader:
    """Reads `temporary_files.yml` from the repository root. A missing file means every list is empty."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def load(self) -> TemporaryFilesConfig:
        """Load and validate `temporary_files.yml`.

        Returns:
            The validated content, or empty lists when the file does not exist.

        Raises:
            InvalidTemporaryFilesConfig: If the file is not valid YAML or breaks the model.
        """
        file = self._root / CONFIG_PATH
        if not file.is_file():
            return TemporaryFilesConfig()
        try:
            content = yaml.load(file.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        except (yaml.YAMLError, UnicodeDecodeError) as error:
            raise InvalidTemporaryFilesConfig([Problem(CONFIG_PATH, self._describe_yaml_error(error))]) from error
        try:
            return TemporaryFilesConfig.model_validate(content or {})
        except ValidationError as error:
            raise InvalidTemporaryFilesConfig(
                [Problem(CONFIG_PATH, self._describe(issue)) for issue in error.errors()]
            ) from error

    @staticmethod
    def _describe_yaml_error(error: Exception) -> str:
        """Turn a YAML failure into one line that names the line number when it is known."""
        mark = getattr(error, "problem_mark", None)
        reason = getattr(error, "problem", None) or " ".join(str(error).split())
        return f"invalid YAML at line {mark.line + 1}: {reason}" if mark else f"invalid YAML: {reason}"

    @staticmethod
    def _describe(issue: Any) -> str:
        """Turn one validation issue into `field.location: what is wrong`."""
        location = ".".join(str(part) for part in issue["loc"])
        return f"{location}: {issue['msg']}" if location else issue["msg"]


class PatternList:
    """A list of `.gitignore`-style patterns that paths can be tested against."""

    def __init__(self, patterns: Sequence[str]) -> None:
        self._spec = GitIgnoreSpec.from_lines(patterns)

    def matches(self, path: PurePosixPath) -> bool:
        """Tell whether any pattern in the list matches `path`."""
        return self._spec.match_file(str(path))


def is_document(path: PurePosixPath) -> bool:
    """Tell whether a file counts as documentation by its extension."""
    return path.suffix.lower() in DOCUMENT_SUFFIXES


class TemporaryFilesChecker:
    """Applies the rules of `temporary_files.yml` to the files that a `FileSource` reports."""

    def __init__(self, root: Path, files: FileSource, loader: TemporaryFilesConfigLoader | None = None) -> None:
        self._root = root
        self._files = files
        self._loader = loader or TemporaryFilesConfigLoader(root)

    def check(self) -> list[Problem]:
        """Return committed documents the user has not approved, and temporary places Git does not ignore."""
        try:
            config = self._loader.load()
        except InvalidTemporaryFilesConfig as error:
            return list(error.problems)
        return [*self._unapproved_documents(config), *self._unignored_temporary_places(config)]

    def locked(self) -> list[Problem]:
        """Return staged changes to approved documents and to `temporary_files.yml`; these need authorization."""
        try:
            config = self._loader.load()
        except InvalidTemporaryFilesConfig as error:
            return list(error.problems)
        approved = PatternList(config.approved_docs)
        return [
            Problem(path, f"locked; commit with SKIP={LOCK_HOOK_ID} only if the user explicitly authorized this change")
            for path in self._files.staged_changes()
            if path == CONFIG_PATH or (is_document(path) and approved.matches(path))
        ]

    def _unapproved_documents(self, config: TemporaryFilesConfig) -> list[Problem]:
        """Report each committed document that no `approved_docs` pattern covers."""
        approved = PatternList(config.approved_docs)
        return [
            Problem(
                path,
                "not approved for commits; keep it in a temporary place, "
                f"or ask the user to approve it in {CONFIG_NAME}",
            )
            for path in self._files.tracked_files()
            if is_document(path) and not approved.matches(path)
        ]

    def _unignored_temporary_places(self, config: TemporaryFilesConfig) -> list[Problem]:
        """Report each `temporary` entry that is not a line in the root `.gitignore`."""
        ignore_file = self._root / GITIGNORE_PATH
        ignored = (
            {line.strip() for line in ignore_file.read_text(encoding="utf-8").splitlines()}
            if ignore_file.is_file()
            else set()
        )
        return [
            Problem(CONFIG_PATH, f"temporary: `{entry}` must also be a line in {GITIGNORE_PATH}")
            for entry in config.temporary
            if entry not in ignored
        ]


def find_repository_root(start: Path) -> Path:
    """Return the top-level directory of the Git repository that contains `start`."""
    output = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=start, check=True, capture_output=True, text=True
    ).stdout
    return Path(output.strip())


def main(arguments: Sequence[str] | None = None) -> int:
    """Run one of the checks from the command line and return the process exit status."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("mode", choices=["check", "locked"], help="which check to run")
    parser.add_argument(
        "--root", type=Path, help="repository root; defaults to the Git repository of the current directory"
    )
    options = parser.parse_args(arguments)
    root = (options.root or find_repository_root(Path.cwd())).resolve()

    checker = TemporaryFilesChecker(root=root, files=GitFileSource(root))
    problems = checker.check() if options.mode == "check" else checker.locked()
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
