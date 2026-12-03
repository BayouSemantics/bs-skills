"""Shared fixtures: valid readme content that individual tests alter."""

from typing import Any

import pytest


@pytest.fixture
def main_content() -> dict[str, Any]:
    """Content of a valid top-level `README.yml`."""
    return {
        "about": {
            "description": "Support-ticket triage assistant. Classifies tickets and drafts replies.",
            "users": "Support staff at mid-size software companies.",
            "status": "beta",
        },
        "actions": {
            "run": {"local": "Run `make dev` using `Makefile`."},
            "deploy": {"production": "Run `make deploy-production` using `Makefile`."},
            "access": {"production": "Run `ssh triage-production`; alias is in `infrastructure/ssh_config`."},
        },
        "secrets": "Load variables from `.env`.",
        "hosting": "AWS us-east-1; resources are defined with Terraform in `infrastructure/`.",
        "pinned_locations": [{"path": "infrastructure", "purpose": "Defines all production cloud resources"}],
        "external_resources": [
            {
                "url": "https://grafana.internal.example.com/d/triage-api",
                "purpose": "Dashboard of API errors for production",
                "access": "Needs VPN; sign in with company single sign-on.",
            }
        ],
    }


@pytest.fixture
def sub_content() -> dict[str, Any]:
    """Content of a valid `README.yml` in a sub-directory."""
    return {
        "about": {"description": "Review-queue web app where support staff approve drafted replies."},
        "actions": {"run": {"tests": "Run `npm test` from this directory."}},
        "pinned_locations": [{"path": "src", "purpose": "Screens and components of the review queue"}],
    }
