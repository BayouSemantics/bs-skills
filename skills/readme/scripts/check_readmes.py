#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic>=2.11,<3", "pyyaml>=6,<7"]
# ///
"""Check every `README.yml` in a repository against the readme standard.

Exits with status 1 and prints one line per problem when any check fails.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Hashable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Protocol

import yaml
from pydantic import ValidationError
from readme_typing import Actions, MainReadme, Readme, SubReadme

README_NAME = "README.yml"
MAIN_README_PATH = PurePosixPath(README_NAME)
MISSPELLED_README_NAMES = ("readme.yml", "readme.yaml")
SET_ONCE_FIELDS = ("secrets", "hosting")


@dataclass(frozen=True)
class Problem:
    """One failed check, tied to the file that caused it."""

    path: PurePosixPath
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


class InvalidReadme(Exception):
    """A `README.yml` could not be read, parsed, or validated."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        super().__init__("; ".join(str(problem) for problem in problems))
        self.problems = tuple(problems)


class FileLister(Protocol):
    """Source of the files that the check should consider."""

    def list_files(self) -> Sequence[PurePosixPath]:
        """Return file paths relative to the repository root."""
        ...


class GitFileLister:
    """Lists the files Git tracks or has staged, skipping any that are gone from disk."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def list_files(self) -> Sequence[PurePosixPath]:
        """Return file paths relative to the repository root."""
        output = subprocess.run(
            ["git", "ls-files", "--cached", "-z"],
            cwd=self._root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        names = [name for name in output.split("\0") if name]
        return [PurePosixPath(name) for name in names if (self._root / name).is_file()]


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


@dataclass(frozen=True)
class LoadedReadme:
    """A validated `README.yml` together with its path in the repository."""

    path: PurePosixPath
    readme: Readme

    @property
    def directory(self) -> PurePosixPath:
        """Directory that this readme describes, relative to the repository root."""
        return self.path.parent

    def instructions(self) -> Iterator[tuple[str, str]]:
        """Yield each action instruction as a (label, text) pair, such as ("actions.run.tests", "Run ...")."""
        for action in Actions.model_fields:
            entries: dict[str, str] = getattr(self.readme.actions, action) or {}
            for name, text in entries.items():
                yield f"actions.{action}.{name}", text


class ReadmeLoader:
    """Reads a `README.yml` from disk and validates it against the model for its location."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def load(self, path: PurePosixPath) -> LoadedReadme:
        """Load one readme.

        Args:
            path: Location of the readme, relative to the repository root.

        Returns:
            The validated readme.

        Raises:
            InvalidReadme: If the file is not valid YAML or breaks the readme model.
        """
        model = MainReadme if path == MAIN_README_PATH else SubReadme
        try:
            content = yaml.load((self._root / path).read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
        except (yaml.YAMLError, UnicodeDecodeError) as error:
            raise InvalidReadme([Problem(path, self._describe_yaml_error(error))]) from error
        try:
            return LoadedReadme(path, model.model_validate(content))
        except ValidationError as error:
            raise InvalidReadme([Problem(path, self._describe(issue)) for issue in error.errors()]) from error

    @staticmethod
    def _describe_yaml_error(error: Exception) -> str:
        """Turn a YAML failure into one line that names the line number when it is known."""
        mark = getattr(error, "problem_mark", None)
        reason = getattr(error, "problem", None) or " ".join(str(error).split())
        return f"invalid YAML at line {mark.line + 1}: {reason}" if mark else f"invalid YAML: {reason}"

    @staticmethod
    def _describe(issue: Any) -> str:
        """Turn one validation issue into `field.location: what is wrong`."""
        location = ".".join(str(part) for part in issue["loc"] if not str(part).startswith(("str-enum", "constrained")))
        return f"{location}: {issue['msg']}" if location else issue["msg"]


@dataclass(frozen=True)
class Repository:
    """Everything the rules look at: the listed files and the readmes that loaded cleanly."""

    root: Path
    files: tuple[PurePosixPath, ...]
    readmes: tuple[LoadedReadme, ...]

    @property
    def main(self) -> LoadedReadme | None:
        """The top-level readme, if it loaded."""
        return next((loaded for loaded in self.readmes if loaded.path == MAIN_README_PATH), None)

    @property
    def subs(self) -> tuple[LoadedReadme, ...]:
        """Every readme below the top level."""
        return tuple(loaded for loaded in self.readmes if loaded.path != MAIN_README_PATH)


class Rule(Protocol):
    """One check over the whole repository."""

    def problems(self, repository: Repository) -> list[Problem]:
        """Return every problem this rule finds."""
        ...


class MainReadmeExists:
    """The repository has a top-level `README.yml`."""

    def problems(self, repository: Repository) -> list[Problem]:
        """Return every problem this rule finds."""
        if MAIN_README_PATH in repository.files:
            return []
        return [Problem(MAIN_README_PATH, "missing; every repository needs a top-level README.yml")]


class ReadmeNameIsExact:
    """A YAML readme is spelled exactly `README.yml`, so that it is found and checked."""

    def problems(self, repository: Repository) -> list[Problem]:
        """Return every problem this rule finds."""
        return [
            Problem(path, f"rename to {README_NAME}; a readme under any other spelling is not checked")
            for path in repository.files
            if path.name != README_NAME and path.name.lower() in MISSPELLED_README_NAMES
        ]


class PinnedPathsExist:
    """Every pinned location points at a file or directory that exists."""

    def problems(self, repository: Repository) -> list[Problem]:
        """Return every problem this rule finds."""
        return [
            Problem(loaded.path, f"pinned_locations: `{location.path}` does not exist in `{loaded.directory}/`")
            for loaded in repository.readmes
            for location in loaded.readme.pinned_locations
            if not (repository.root / loaded.directory / location.path).exists()
        ]


class ActionTextIsUnique:
    """No action instruction appears with identical text in two readmes."""

    def problems(self, repository: Repository) -> list[Problem]:
        """Return every problem this rule finds."""
        first_seen: dict[str, tuple[PurePosixPath, str]] = {}
        found: list[Problem] = []
        for loaded in repository.readmes:
            for label, text in loaded.instructions():
                path, first_label = first_seen.setdefault(text, (loaded.path, label))
                if path != loaded.path:
                    found.append(
                        Problem(loaded.path, f"{label} repeats {first_label} of {path}; keep it in one readme")
                    )
        return found


class SubAnswersDifferFromMain:
    """A sub-readme sets `secrets` or `hosting` only when its answer differs from the main readme."""

    def problems(self, repository: Repository) -> list[Problem]:
        """Return every problem this rule finds."""
        if repository.main is None:
            return []
        return [
            Problem(sub.path, f"{field} is identical to {MAIN_README_PATH}; set it here only when it differs")
            for sub in repository.subs
            for field in SET_ONCE_FIELDS
            if getattr(sub.readme, field) is not None
            and getattr(sub.readme, field) == getattr(repository.main.readme, field)
        ]


DEFAULT_RULES: tuple[Rule, ...] = (
    MainReadmeExists(),
    ReadmeNameIsExact(),
    PinnedPathsExist(),
    ActionTextIsUnique(),
    SubAnswersDifferFromMain(),
)


class ReadmeChecker:
    """Loads every `README.yml` the lister reports and applies each rule to the result."""

    def __init__(
        self,
        root: Path,
        lister: FileLister,
        loader: ReadmeLoader | None = None,
        rules: Sequence[Rule] = DEFAULT_RULES,
    ) -> None:
        self._root = root
        self._lister = lister
        self._loader = loader or ReadmeLoader(root)
        self._rules = rules

    def check(self) -> list[Problem]:
        """Return every problem found, loading problems first and then each rule in order."""
        files = tuple(self._lister.list_files())
        problems: list[Problem] = []
        readmes: list[LoadedReadme] = []
        for path in sorted(path for path in files if path.name == README_NAME):
            try:
                readmes.append(self._loader.load(path))
            except InvalidReadme as error:
                problems.extend(error.problems)
        repository = Repository(self._root, files, tuple(readmes))
        for rule in self._rules:
            problems.extend(rule.problems(repository))
        return problems


def find_repository_root(start: Path) -> Path:
    """Return the top-level directory of the Git repository that contains `start`."""
    output = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=start, check=True, capture_output=True, text=True
    ).stdout
    return Path(output.strip())


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the check from the command line and return the process exit status."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root", type=Path, help="repository root; defaults to the Git repository of the current directory"
    )
    options = parser.parse_args(arguments)
    root = (options.root or find_repository_root(Path.cwd())).resolve()

    problems = ReadmeChecker(root=root, lister=GitFileLister(root)).check()
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
