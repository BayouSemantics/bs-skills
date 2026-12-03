"""The readme models accept the agreed standard and reject everything outside it."""

from typing import Any

import pytest
from pydantic import ValidationError
from readme_typing import (
    ACTION_ENTRY_LIMIT,
    ACTION_NAME_CHARACTER_LIMIT,
    DESCRIPTION_CHARACTER_LIMIT,
    EXTERNAL_RESOURCE_LIMIT,
    PINNED_LOCATION_LIMIT,
    SHORT_TEXT_CHARACTER_LIMIT,
    WEB_ADDRESS_CHARACTER_LIMIT,
    Actions,
    ExternalResource,
    MainAbout,
    MainReadme,
    PinnedLocation,
    ReleaseStatus,
    SubReadme,
)


def test_main_readme_accepts_full_content(main_content: dict[str, Any]) -> None:
    readme = MainReadme.model_validate(main_content)

    assert readme.about.status is ReleaseStatus.BETA
    assert readme.actions.run == {"local": "Run `make dev` using `Makefile`."}
    assert str(readme.pinned_locations[0].path) == "infrastructure"


def test_sub_readme_accepts_description_alone() -> None:
    readme = SubReadme.model_validate({"about": {"description": "A sub-project."}})

    assert readme.actions.run is None
    assert readme.pinned_locations == ()
    assert readme.external_resources == ()


def test_custom_action_names_are_accepted(main_content: dict[str, Any]) -> None:
    main_content["actions"] = {"run": {"database_migrations": "x"}, "deploy": {"demo": "x"}}

    readme = MainReadme.model_validate(main_content)

    assert "database_migrations" in readme.actions.run
    assert "demo" in readme.actions.deploy


def test_values_cannot_change_after_loading(main_content: dict[str, Any]) -> None:
    readme = MainReadme.model_validate(main_content)

    with pytest.raises(ValidationError):
        readme.secrets = "changed"


def test_text_at_each_limit_is_accepted(main_content: dict[str, Any]) -> None:
    main_content["about"]["description"] = "x" * DESCRIPTION_CHARACTER_LIMIT
    main_content["secrets"] = "x" * SHORT_TEXT_CHARACTER_LIMIT
    main_content["actions"] = {"run": {f"name_{index}": "x" for index in range(ACTION_ENTRY_LIMIT)}}
    main_content["pinned_locations"] = [{"path": f"a{index}", "purpose": "p"} for index in range(PINNED_LOCATION_LIMIT)]

    MainReadme.model_validate(main_content)


def _resource(**changes: Any) -> dict[str, Any]:
    return {"url": "https://example.com", "purpose": "p", **changes}


MAIN_REJECTIONS: dict[str, dict[str, Any]] = {
    "unknown top-level key": {"subprojects": ["services/api"]},
    "about without users": {"about": {"description": "x", "status": "beta"}},
    "unknown status": {"about": {"description": "x", "users": "y", "status": "production"}},
    "description over limit": {
        "about": {"description": "x" * (DESCRIPTION_CHARACTER_LIMIT + 1), "users": "y", "status": "beta"}
    },
    "short text over limit": {"secrets": "x" * (SHORT_TEXT_CHARACTER_LIMIT + 1)},
    "empty text": {"hosting": "   "},
    "multi-line text": {"hosting": "line one\nline two"},
    "non-text value": {"secrets": 123},
    "empty actions section": {"actions": None},
    "unknown action": {"actions": {"monitor": {"production": "x"}}},
    "action given as plain text": {"actions": {"deploy": "Run `make deploy`."}},
    "action with no entries": {"actions": {"run": {}}},
    "too many action entries": {"actions": {"run": {f"name_{index}": "x" for index in range(ACTION_ENTRY_LIMIT + 1)}}},
    "badly shaped action name": {"actions": {"run": {"Run Tests!": "x"}}},
    "action name over limit": {"actions": {"access": {"a" * (ACTION_NAME_CHARACTER_LIMIT + 1): "x"}}},
    "instruction over limit": {"actions": {"deploy": {"production": "x" * (SHORT_TEXT_CHARACTER_LIMIT + 1)}}},
    "too many pinned locations": {
        "pinned_locations": [{"path": f"a{index}", "purpose": "p"} for index in range(PINNED_LOCATION_LIMIT + 1)]
    },
    "pinned path leaving the directory": {"pinned_locations": [{"path": "../other", "purpose": "p"}]},
    "absolute pinned path": {"pinned_locations": [{"path": "/etc/hosts", "purpose": "p"}]},
    "pinned location without purpose": {"pinned_locations": [{"path": "src"}]},
    "too many external resources": {"external_resources": [_resource()] * (EXTERNAL_RESOURCE_LIMIT + 1)},
    "external resource that is not a link": {"external_resources": [_resource(url="the shared drive")]},
    "external resource with wrong scheme": {"external_resources": [_resource(url="ftp://example.com/file")]},
    "external resource with credentials": {"external_resources": [_resource(url="https://user:secret@example.com")]},
    "external resource link over limit": {
        "external_resources": [_resource(url="https://example.com/" + "a" * WEB_ADDRESS_CHARACTER_LIMIT)]
    },
    "external resource access over limit": {
        "external_resources": [_resource(access="x" * (SHORT_TEXT_CHARACTER_LIMIT + 1))]
    },
    "external resource with unknown key": {"external_resources": [_resource(owner="someone")]},
}


@pytest.mark.parametrize("changes", MAIN_REJECTIONS.values(), ids=MAIN_REJECTIONS.keys())
def test_main_readme_rejects(main_content: dict[str, Any], changes: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MainReadme.model_validate({**main_content, **changes})


def test_main_readme_rejects_missing_about(main_content: dict[str, Any]) -> None:
    del main_content["about"]

    with pytest.raises(ValidationError):
        MainReadme.model_validate(main_content)


@pytest.mark.parametrize("field", ["users", "status"])
def test_sub_readme_rejects_main_only_about_fields(sub_content: dict[str, Any], field: str) -> None:
    sub_content["about"][field] = "beta"

    with pytest.raises(ValidationError):
        SubReadme.model_validate(sub_content)


def test_every_field_description_fits_the_short_text_limit() -> None:
    for model in (MainAbout, Actions, PinnedLocation, ExternalResource, MainReadme, SubReadme):
        for name, field in model.model_fields.items():
            assert field.description, f"{model.__name__}.{name} has no description"
            assert len(field.description) <= SHORT_TEXT_CHARACTER_LIMIT, f"{model.__name__}.{name}"
