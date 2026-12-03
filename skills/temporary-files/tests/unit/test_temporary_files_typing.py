"""The `temporary_files.yml` model accepts named patterns and rejects anything that would cancel the gate."""

import pytest
from pydantic import ValidationError
from temporary_files_typing import PATTERN_CHARACTER_LIMIT, TemporaryFilesConfig


def test_every_list_is_optional() -> None:
    config = TemporaryFilesConfig.model_validate({})

    assert config.approved_docs == ()
    assert config.temporary == ()


@pytest.mark.parametrize(
    "pattern",
    [
        "README.md",
        "docs/api/*.md",
        "docs/",
        "**/SKILL.md",
        "requirements*.txt",
        "tests/fixtures/**/*.txt",
        ".scratch/",
        "**/.scratch/",
        "experiments/*/notes/",
        "notes-*.md",
    ],
)
def test_patterns_that_name_a_file_or_folder_are_accepted(pattern: str) -> None:
    config = TemporaryFilesConfig.model_validate({"approved_docs": [pattern], "temporary": [pattern]})

    assert config.approved_docs == (pattern,)
    assert config.temporary == (pattern,)


@pytest.mark.parametrize("pattern", ["*", "**", "*.md", "**/*.md", "**/*.txt", "*/*.md", "?.md", "[a-z]*.md"])
@pytest.mark.parametrize("field", ["approved_docs", "temporary"])
def test_catch_all_patterns_are_rejected(field: str, pattern: str) -> None:
    with pytest.raises(ValidationError, match="must name a file or folder"):
        TemporaryFilesConfig.model_validate({field: [pattern]})


@pytest.mark.parametrize("field", ["approved_docs", "temporary"])
def test_negation_is_rejected(field: str) -> None:
    with pytest.raises(ValidationError, match="must not start with `!`"):
        TemporaryFilesConfig.model_validate({field: ["!docs/keep.md"]})


@pytest.mark.parametrize(
    "content",
    [
        {"exempt": ["docs/"]},
        {"approved_docs": "README.md"},
        {"approved_docs": [""]},
        {"approved_docs": ["a" * (PATTERN_CHARACTER_LIMIT + 1)]},
        {"approved_docs": [{"path": "README.md", "reason": "Landing page"}]},
    ],
    ids=["unknown key", "plain text in place of a list", "empty pattern", "pattern over limit", "mapping entry"],
)
def test_malformed_content_is_rejected(content: dict) -> None:
    with pytest.raises(ValidationError):
        TemporaryFilesConfig.model_validate(content)


def test_values_cannot_change_after_loading() -> None:
    config = TemporaryFilesConfig.model_validate({"approved_docs": ["README.md"]})

    with pytest.raises(ValidationError):
        config.approved_docs = ()
