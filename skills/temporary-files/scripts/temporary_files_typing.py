"""
Type definitions for `temporary_files.yml`, the file that separates permanent files from temporary files.

NB: THIS FILE MUST NEVER BE EDITED WITHOUT EXPLICIT APPROVAL.
"""

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

CONFIG_NAME = "temporary_files.yml"
PATTERN_CHARACTER_LIMIT = 100
DOCUMENT_SUFFIXES = (".md", ".mdx")

_WILDCARD = re.compile(r"\[[^\]]*\]|[*?]")
_TRAILING_EXTENSION = re.compile(r"\.\w+$")


def _names_something(segment: str) -> bool:
    """Tell whether one path segment of a pattern names a file or folder, beyond a bare file extension."""
    if not _WILDCARD.search(segment):
        return bool(segment)
    return bool(_WILDCARD.sub("", _TRAILING_EXTENSION.sub("", segment)))


def _reject_negation(pattern: str) -> str:
    """Reject a pattern that re-includes files, which would make the lists hard to read."""
    if pattern.startswith("!"):
        raise ValueError("pattern must not start with `!`")
    return pattern


def _reject_catch_all(pattern: str) -> str:
    """Reject a pattern such as `**/*.md` that would match every document in the repository."""
    if not any(_names_something(segment) for segment in pattern.split("/")):
        raise ValueError("pattern must name a file or folder, not only a file extension")
    return pattern


Pattern = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=PATTERN_CHARACTER_LIMIT),
    AfterValidator(_reject_negation),
    AfterValidator(_reject_catch_all),
]
"""Path or wildcard pattern, written in `.gitignore` syntax and relative to the repository root."""


class StrictModel(BaseModel):
    """Base for every type here: unknown keys are rejected and values cannot change after loading."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class TemporaryFilesConfig(StrictModel):
    """Content of `temporary_files.yml`."""

    approved_docs: tuple[Pattern, ...] = Field(
        default=(),
        description="Documentation the user approved. Changing a matching file needs the user's authorization.",
    )
    temporary: tuple[Pattern, ...] = Field(
        default=(),
        description="Places for temporary files. Each entry must also be a line in the root `.gitignore`.",
    )
