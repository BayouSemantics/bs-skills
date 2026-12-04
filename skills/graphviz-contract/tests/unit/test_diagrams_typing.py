"""The index schema accepts valid diagram entries and rejects each broken rule."""

from typing import Any

import pytest
from diagrams_typing import DESCRIPTION_CHARACTER_LIMIT, INDEX_PATH, DiagramIndex, is_valid_diagram_name
from pydantic import ValidationError


def entry(content: dict[str, Any]) -> dict[str, Any]:
    return content["diagrams"][0]


def test_accepts_valid_index(index_content: dict[str, Any]) -> None:
    index = DiagramIndex.model_validate(index_content)
    assert index.diagrams[0].checkpoint is None


@pytest.mark.parametrize(
    "name",
    [
        "request",
        "Api-request-flow",
        "api_request_flow",
        "api request-flow",
        "api--request-flow",
        "-api-request-flow",
        "api-request-flow-",
        "01-api-request-flow",
        "api-request-flow-20261027",
        "api-request-flow-v2",
        "api-request-flow-2026-10-27",
        "api-request-flow-2.1",
    ],
)
def test_rejects_invalid_names(name: str) -> None:
    assert not is_valid_diagram_name(name)


@pytest.mark.parametrize("name", ["system-overview", "agent-context-lifecycle", "s3-storage-flow"])
def test_accepts_scope_subject_names_and_digits_within_words(name: str) -> None:
    assert is_valid_diagram_name(name)


def test_description_limit_is_enforced(index_content: dict[str, Any]) -> None:
    entry(index_content)["description"] = "x" * DESCRIPTION_CHARACTER_LIMIT
    DiagramIndex.model_validate(index_content)
    entry(index_content)["description"] = "x" * (DESCRIPTION_CHARACTER_LIMIT + 1)
    with pytest.raises(ValidationError, match="at most 200 characters"):
        DiagramIndex.model_validate(index_content)


@pytest.mark.parametrize("description", ["", "   ", "first line\nsecond line"])
def test_description_must_be_one_nonempty_line(index_content: dict[str, Any], description: str) -> None:
    entry(index_content)["description"] = description
    with pytest.raises(ValidationError):
        DiagramIndex.model_validate(index_content)


def test_about_must_be_standard_text(index_content: dict[str, Any]) -> None:
    index_content["about"] = "Diagrams."
    with pytest.raises(ValidationError, match="about"):
        DiagramIndex.model_validate(index_content)
    del index_content["about"]
    with pytest.raises(ValidationError, match="about"):
        DiagramIndex.model_validate(index_content)


@pytest.mark.parametrize("path", ["../outside", "/abs/path", "src//api", "src\\api", "./src", ""])
def test_rejects_paths_outside_repository(index_content: dict[str, Any], path: str) -> None:
    entry(index_content)["paths"] = [path]
    with pytest.raises(ValidationError, match="repository-relative"):
        DiagramIndex.model_validate(index_content)


@pytest.mark.parametrize("path", [INDEX_PATH, "docs/", "docs/graphviz-contracts/"])
def test_paths_cannot_cover_the_index(index_content: dict[str, Any], path: str) -> None:
    entry(index_content)["paths"] = [path]
    with pytest.raises(ValidationError, match="cannot cover"):
        DiagramIndex.model_validate(index_content)


def test_rejects_empty_and_duplicate_paths(index_content: dict[str, Any]) -> None:
    entry(index_content)["paths"] = []
    with pytest.raises(ValidationError):
        DiagramIndex.model_validate(index_content)
    entry(index_content)["paths"] = ["src/api/", "src/api/"]
    with pytest.raises(ValidationError, match="duplicate paths: src/api/"):
        DiagramIndex.model_validate(index_content)


def test_rejects_duplicate_names_and_empty_index(index_content: dict[str, Any]) -> None:
    index_content["diagrams"].append(dict(entry(index_content)))
    with pytest.raises(ValidationError, match="duplicate diagram names: api-request-flow"):
        DiagramIndex.model_validate(index_content)
    index_content["diagrams"] = []
    with pytest.raises(ValidationError):
        DiagramIndex.model_validate(index_content)


@pytest.mark.parametrize("checkpoint", ["sha256:abc", "md5:" + "0" * 64, "sha256:" + "A" * 64])
def test_rejects_malformed_checkpoints(index_content: dict[str, Any], checkpoint: str) -> None:
    entry(index_content)["checkpoint"] = checkpoint
    with pytest.raises(ValidationError):
        DiagramIndex.model_validate(index_content)


def test_rejects_unknown_keys(index_content: dict[str, Any]) -> None:
    entry(index_content)["owner"] = "someone"
    with pytest.raises(ValidationError, match="owner"):
        DiagramIndex.model_validate(index_content)
