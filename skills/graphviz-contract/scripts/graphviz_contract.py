#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic>=2.11,<3", "pyyaml>=6,<7"]
# ///
"""Check and update diagram review checkpoints against Git's staging area."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from diagrams_typing import (
    CONTRACT_DIR,
    INDEX_PATH,
    DiagramEntry,
    DiagramIndex,
    covers,
    is_valid_diagram_name,
    is_valid_repository_path,
)
from pydantic import ValidationError

DOT_DIR = CONTRACT_DIR + "dot/"
REGULAR_FILE_MODES = frozenset({"100644", "100755"})
READABLE_FILE_MODES = REGULAR_FILE_MODES | {"120000"}
CHECKPOINT_HASH_VERSION = b"graphviz-contract-v1"
YAML_LINE_WIDTH = 4096


class ContractError(Exception):
    """An invalid contract or Git state prevents a reliable check."""


class InvalidDiagramIndex(ContractError):
    """The staged diagram index is missing, unreadable, or breaks the index schema."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


@dataclass(frozen=True)
class IndexFile:
    """One file recorded in Git's staging area."""

    mode: str
    oid: str


def git(root: Path | None, *args: str) -> bytes:
    """Run a Git command and return its standard output, raising on failure."""
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=False)
    if result.returncode:
        raise ContractError(result.stderr.decode("utf-8", "replace").strip() or "Git command failed")
    return result.stdout


@dataclass(frozen=True)
class StagingArea:
    """Snapshot of the files in Git's staging area, which every command reads instead of the working tree."""

    root: Path
    files: dict[str, IndexFile]

    @classmethod
    def from_repository(cls) -> StagingArea:
        """Read the staging area of the Git repository containing the current directory."""
        root = Path(git(None, "rev-parse", "--show-toplevel").decode("utf-8", "surrogateescape").rstrip("\n"))
        files = {}
        for record in git(root, "ls-files", "--stage", "-z").split(b"\0"):
            if not record:
                continue
            header, path = record.split(b"\t", 1)
            mode, oid, stage = header.decode("ascii").split()
            if stage != "0":
                raise ContractError("Resolve unmerged files before checking diagram checkpoints.")
            files[path.decode("utf-8", "surrogateescape")] = IndexFile(mode, oid)
        return cls(root, files)

    def read(self, path: str) -> bytes:
        """Return the staged contents of a file."""
        entry = self.files[path]
        if entry.mode not in READABLE_FILE_MODES:
            raise ContractError(f"Unsupported Git file mode {entry.mode}; submodules cannot be covered.")
        return git(self.root, "cat-file", "blob", entry.oid)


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
class LoadedIndex:
    """A validated diagram index together with the staged bytes it was read from."""

    raw: bytes
    index: DiagramIndex


def load_index(staging: StagingArea) -> LoadedIndex:
    """Read and validate the staged diagram index.

    Raises:
        InvalidDiagramIndex: If the index is missing, not valid YAML, or breaks the index schema.
    """
    entry = staging.files.get(INDEX_PATH)
    if entry is None:
        raise InvalidDiagramIndex([f"{INDEX_PATH}: missing; stage the diagram index"])
    if entry.mode not in REGULAR_FILE_MODES:
        raise InvalidDiagramIndex([f"{INDEX_PATH}: must be a regular file"])
    raw = staging.read(INDEX_PATH)
    try:
        content = yaml.load(raw.decode("utf-8"), Loader=UniqueKeyLoader)
    except UnicodeDecodeError as error:
        raise InvalidDiagramIndex([f"{INDEX_PATH}: must be UTF-8 text"]) from error
    except yaml.YAMLError as error:
        raise InvalidDiagramIndex([f"{INDEX_PATH}: {_describe_yaml_error(error)}"]) from error
    try:
        return LoadedIndex(raw, DiagramIndex.model_validate(content))
    except ValidationError as error:
        raise InvalidDiagramIndex(
            [f"{INDEX_PATH}: {_describe_validation_issue(issue, content)}" for issue in error.errors()]
        ) from error


def _describe_yaml_error(error: yaml.YAMLError) -> str:
    """Turn a YAML failure into one line that names the line number when it is known."""
    mark = getattr(error, "problem_mark", None)
    reason = getattr(error, "problem", None) or " ".join(str(error).split())
    return f"invalid YAML at line {mark.line + 1}: {reason}" if mark else f"invalid YAML: {reason}"


def _describe_validation_issue(issue: Any, content: Any) -> str:
    """Turn one validation issue into `location: what is wrong`, naming diagrams instead of list positions."""
    location = [str(part) for part in issue["loc"] if not str(part).startswith(("function-after", "constrained"))]
    if len(issue["loc"]) > 1 and issue["loc"][0] == "diagrams" and isinstance(issue["loc"][1], int):
        try:
            name = content["diagrams"][issue["loc"][1]]["name"]
        except (KeyError, IndexError, TypeError):
            name = None
        if isinstance(name, str) and name:
            location[1] = name
    return f"{'.'.join(location)}: {issue['msg']}" if location else issue["msg"]


def checkpoint(staging: StagingArea, entry: DiagramEntry) -> str:
    """Hash the coverage paths of a diagram and the staged files they cover."""
    digest = hashlib.sha256()

    def add(value: bytes) -> None:
        digest.update(len(value).to_bytes(8, "big"))
        digest.update(value)

    add(CHECKPOINT_HASH_VERSION)
    for path in sorted(entry.paths):
        add(path.encode("utf-8"))
    add(b"files")
    for path, file in sorted(staging.files.items()):
        if any(covers(pattern, path) for pattern in entry.paths):
            add(path.encode("utf-8", "surrogateescape"))
            add(file.mode.encode("ascii"))
            add(staging.read(path))
    return "sha256:" + digest.hexdigest()


def serialize_index(index: DiagramIndex) -> bytes:
    """Write the index in the canonical layout that the `checkpoint` command produces."""
    content = index.model_dump(mode="json", exclude_none=True)
    return yaml.safe_dump(content, sort_keys=False, allow_unicode=True, width=YAML_LINE_WIDTH).encode("utf-8")


def check(staging: StagingArea) -> int:
    """Report every diagram health failure in the staging area and return the exit status."""
    failures: list[str] = []
    try:
        index: DiagramIndex | None = load_index(staging).index
    except InvalidDiagramIndex as error:
        failures.extend(error.problems)
        index = None
    dot_names: set[str] = set()
    for filename in staging.files:
        if filename.startswith(DOT_DIR) and filename.lower().endswith(".dot"):
            name = filename[len(DOT_DIR) : -len(".dot")]
            dot_names.add(name)
            if not filename.endswith(".dot"):
                failures.append(f"{filename}: use lowercase .dot extension")
            if not is_valid_diagram_name(name):
                failures.append(
                    f"{name}: invalid diagram name; use lowercase scope-subject words separated by single hyphens, "
                    "without numeric date/order tokens or vN versions"
                )
    if index is not None:
        entry_names = {entry.name for entry in index.diagrams}
        for name in sorted(dot_names - entry_names):
            failures.append(f"{name}: DOT source has no entry in {INDEX_PATH}")
        for name in sorted(entry_names - dot_names):
            failures.append(f"{name}: missing DOT source ({DOT_DIR}{name}.dot)")
        for entry in index.diagrams:
            for path in entry.paths:
                if not any(covers(path, filename) for filename in staging.files):
                    failures.append(f"{entry.name}: coverage path matches no staged files: {path}")
            if entry.checkpoint is None:
                failures.append(f"{entry.name}: missing checkpoint")
            elif entry.checkpoint != checkpoint(staging, entry):
                failures.append(f"{entry.name}: covered staged files changed")
    if failures:
        for failure in failures:
            print(failure, file=sys.stderr)
        print("Fix the reported diagram issues and stage the relevant files.", file=sys.stderr)
        return 1
    print(f"Diagram health checks passed ({len(index.diagrams) if index else 0} checked).")
    return 0


def update(staging: StagingArea, names: list[str]) -> int:
    """Record fresh checkpoints for the named diagrams in the working copy of the index."""
    loaded = load_index(staging)
    missing = sorted(set(names) - {entry.name for entry in loaded.index.diagrams})
    if missing:
        raise ContractError("Unknown diagrams: " + ", ".join(missing))
    path = staging.root / INDEX_PATH
    try:
        current = path.read_bytes()
    except OSError as error:
        raise ContractError(f"{INDEX_PATH}: cannot read working file: {error}") from error
    if path.is_symlink() or current != loaded.raw:
        raise ContractError(f"{INDEX_PATH}: stage its working changes before updating checkpoints.")
    diagrams = tuple(
        entry.model_copy(update={"checkpoint": checkpoint(staging, entry)}) if entry.name in names else entry
        for entry in loaded.index.diagrams
    )
    path.write_bytes(serialize_index(loaded.index.model_copy(update={"diagrams": diagrams})))
    print(f"Updated {INDEX_PATH} ({', '.join(dict.fromkeys(names))}); stage this file to include the checkpoint.")
    return 0


def find(staging: StagingArea, paths: list[str], staged: bool) -> int:
    """Print the diagrams covering the given or staged paths as JSON."""
    if staged:
        paths = [
            path.decode("utf-8", "surrogateescape")
            for path in git(staging.root, "diff", "--cached", "--name-only", "--no-renames", "-z", "--").split(b"\0")
            if path
        ]
    elif not paths:
        raise ContractError("Provide repository-relative paths or use --staged.")
    if any(not is_valid_repository_path(path) or path.endswith("/") for path in paths):
        raise ContractError("Changed paths must be repository-relative file paths.")
    matches = {
        entry.name: sorted(path for path in set(paths) if any(covers(pattern, path) for pattern in entry.paths))
        for entry in load_index(staging).index.diagrams
    }
    print(json.dumps({name: covered for name, covered in matches.items() if covered}, indent=2))
    return 0


def main() -> int:
    """Run the command line and return the process exit status."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="check the staged diagram index, DOT sources, coverage paths, and checkpoints")
    refresh = commands.add_parser("checkpoint", help="update checkpoints after reviewing diagrams")
    refresh.add_argument("diagrams", nargs="+", help="diagram names from the index")
    search = commands.add_parser("find", help="find diagrams covering changed paths")
    search.add_argument("--staged", action="store_true", help="use staged changes, including both sides of renames")
    search.add_argument("paths", nargs="*", help="changed repository-relative file paths")
    args = parser.parse_args()
    try:
        if args.command == "find" and args.staged and args.paths:
            raise ContractError("Use either --staged or explicit paths, not both.")
        staging = StagingArea.from_repository()
        if args.command == "check":
            return check(staging)
        if args.command == "checkpoint":
            return update(staging, args.diagrams)
        return find(staging, args.paths, args.staged)
    except InvalidDiagramIndex as error:
        for problem in error.problems:
            print(problem, file=sys.stderr)
        return 2
    except (ContractError, OSError) as error:
        print(f"graphviz-contract: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
