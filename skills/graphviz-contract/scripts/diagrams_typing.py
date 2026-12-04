"""
Type definitions for `docs/graphviz-contracts/diagrams.yml`, the index of maintained diagrams.

The index lists every maintained diagram, from the highest-level view down to low-level systems,
with the source paths it covers and the checkpoint of its last review.
"""

import re
from collections import Counter
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, model_validator

CONTRACT_DIR = "docs/graphviz-contracts/"
INDEX_PATH = CONTRACT_DIR + "diagrams.yml"
DESCRIPTION_CHARACTER_LIMIT = 200
DIAGRAM_NAME_PATTERN = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+\Z")
NUMBER_OR_VERSION_PATTERN = re.compile(r"(?:[0-9]+|v[0-9]+)\Z")
CHECKPOINT_PATTERN = r"^sha256:[0-9a-f]{64}$"
ABOUT_TEXT = "Graphviz diagram contracts; read, edit, and sync them with the graphviz-contract skill."


def is_valid_diagram_name(name: str) -> bool:
    """Check scope-subject syntax and reject numeric date/order tokens and `vN` version tokens."""
    return bool(DIAGRAM_NAME_PATTERN.fullmatch(name)) and not any(
        NUMBER_OR_VERSION_PATTERN.fullmatch(token) for token in name.split("-")
    )


def is_valid_repository_path(value: str) -> bool:
    """Check that a path is relative to the repository root and cannot escape it."""
    if not value or "\\" in value or "\0" in value or PurePosixPath(value).is_absolute():
        return False
    return all(part not in {"", ".", ".."} for part in value.removesuffix("/").split("/"))


def covers(pattern: str, path: str) -> bool:
    """Check whether a coverage pattern matches a file; a trailing `/` matches a directory recursively."""
    return path.startswith(pattern) if pattern.endswith("/") else path == pattern


def _require_valid_diagram_name(name: str) -> str:
    if not is_valid_diagram_name(name):
        raise ValueError(
            "invalid diagram name; use lowercase scope-subject words separated by single hyphens, "
            "without numeric date/order tokens or vN versions"
        )
    return name


def _reject_line_breaks(text: str) -> str:
    if "\n" in text or "\r" in text:
        raise ValueError("text must be a single line")
    return text


def _require_coverage_path(path: str) -> str:
    if not is_valid_repository_path(path):
        raise ValueError("path must be a repository-relative file or directory path")
    if covers(path, INDEX_PATH):
        raise ValueError(f"path cannot cover {INDEX_PATH}, which stores the checkpoints")
    return path


DiagramName = Annotated[str, AfterValidator(_require_valid_diagram_name)]
"""Lowercase `<scope>-<subject>` name shared by the DOT source, the PNG render, and the index entry."""

DescriptionText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=DESCRIPTION_CHARACTER_LIMIT),
    AfterValidator(_reject_line_breaks),
]
"""Single line saying what the diagram shows, used to discover relevant diagrams."""

CoveragePath = Annotated[str, AfterValidator(_require_coverage_path)]
"""Repository-relative file path, or directory path with a trailing `/` to cover it recursively."""

Checkpoint = Annotated[str, StringConstraints(pattern=CHECKPOINT_PATTERN)]
"""Hash of the covered staged files at the last review; written only by the `checkpoint` command."""


class StrictModel(BaseModel):
    """Base for every index type: unknown keys are rejected and values cannot change after loading."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class DiagramEntry(StrictModel):
    """One maintained diagram and the source code it documents."""

    name: DiagramName = Field(description="Give the basename shared by the diagram's DOT source and PNG render.")
    description: DescriptionText = Field(description="Say what the diagram shows, for discovering relevant diagrams.")
    paths: tuple[CoveragePath, ...] = Field(
        min_length=1, description="List the source files and directories whose changes require reviewing the diagram."
    )
    checkpoint: Checkpoint | None = Field(
        default=None, description="Leave to the `checkpoint` command; it records the last review."
    )

    @model_validator(mode="after")
    def _reject_duplicate_paths(self) -> Self:
        duplicates = sorted(path for path, count in Counter(self.paths).items() if count > 1)
        if duplicates:
            raise ValueError("duplicate paths: " + ", ".join(duplicates))
        return self


class DiagramIndex(StrictModel):
    """Every maintained diagram, ordered from the highest-level view down to low-level systems."""

    about: Literal[ABOUT_TEXT] = Field(description="Copy the standard one-line pointer to the graphviz-contract skill.")
    diagrams: tuple[DiagramEntry, ...] = Field(
        min_length=1, description="List each maintained diagram once, keeping related diagrams together."
    )

    @model_validator(mode="after")
    def _reject_duplicate_names(self) -> Self:
        duplicates = sorted(name for name, count in Counter(entry.name for entry in self.diagrams).items() if count > 1)
        if duplicates:
            raise ValueError("duplicate diagram names: " + ", ".join(duplicates))
        return self
