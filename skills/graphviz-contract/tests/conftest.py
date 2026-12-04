"""Shared fixtures: valid diagram index content that individual tests alter."""

from typing import Any

import pytest
from diagrams_typing import ABOUT_TEXT


@pytest.fixture
def index_content() -> dict[str, Any]:
    """Content of a valid `diagrams.yml` before any checkpoint is recorded."""
    return {
        "about": ABOUT_TEXT,
        "diagrams": [
            {
                "name": "api-request-flow",
                "description": "How an API request moves from routing to the configured handlers.",
                "paths": ["src/api/", "src/config.py"],
            }
        ],
    }
