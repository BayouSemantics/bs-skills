"""
Type definitions for the `README.yml` standard.

A `README.yml` at the top level of a repository is a `MainReadme`.
A `README.yml` in any sub-directory is a `SubReadme`.

NB: THIS FILE MUST NEVER BE EDITED WITHOUT EXPLICIT APPROVAL.
"""

from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated

from pydantic import AfterValidator, AnyUrl, BaseModel, ConfigDict, Field, StringConstraints, UrlConstraints

SHORT_TEXT_CHARACTER_LIMIT = 100
DESCRIPTION_CHARACTER_LIMIT = 200
PINNED_LOCATION_LIMIT = 10
EXTERNAL_RESOURCE_LIMIT = 10
WEB_ADDRESS_CHARACTER_LIMIT = 200
ACTION_NAME_CHARACTER_LIMIT = 30
ACTION_ENTRY_LIMIT = 5


def _reject_line_breaks(text: str) -> str:
    """Reject text that spans more than one line."""
    if "\n" in text or "\r" in text:
        raise ValueError("text must be a single line")
    return text


def _require_path_inside_directory(path: PurePosixPath) -> PurePosixPath:
    """Reject a path that could point outside the directory of its readme."""
    if path.is_absolute() or ".." in path.parts:
        raise ValueError("path must be relative to the directory of this readme and stay inside it")
    return path


def _reject_credentials_in_web_address(address: AnyUrl) -> AnyUrl:
    """Reject a web address that embeds a user name or password."""
    if address.username or address.password:
        raise ValueError("web address must not contain a user name or password")
    return address


ShortText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=SHORT_TEXT_CHARACTER_LIMIT),
    AfterValidator(_reject_line_breaks),
]
"""Single line of clear, information-dense text."""

DescriptionText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=DESCRIPTION_CHARACTER_LIMIT),
    AfterValidator(_reject_line_breaks),
]
"""Single line of clear, information-dense text, with extra room for a project description."""

RelativePath = Annotated[PurePosixPath, AfterValidator(_require_path_inside_directory)]
"""Path to a file or directory, relative to the directory of the readme that names it."""

WebAddress = Annotated[
    AnyUrl,
    UrlConstraints(allowed_schemes=["https", "http"], max_length=WEB_ADDRESS_CHARACTER_LIMIT),
    AfterValidator(_reject_credentials_in_web_address),
]
"""Link to a resource outside the repository."""

CustomName = Annotated[
    str,
    StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=ACTION_NAME_CHARACTER_LIMIT),
]
"""Lowercase name with underscores. Use one only when the user explicitly asks for a non-standard name."""


class StandardRunTarget(StrEnum):
    """Standard names for the things a project can run."""

    LOCAL = "local"  # start a local development instance
    TESTS = "tests"  # run the automated tests
    EVALUATIONS = "evaluations"  # run the evaluations


class StandardEnvironment(StrEnum):
    """Standard names for the environments a project is deployed to."""

    PRODUCTION = "production"
    STAGING = "staging"
    DEVELOPMENT = "development"


RunInstructions = Annotated[
    dict[StandardRunTarget | CustomName, ShortText],
    Field(min_length=1, max_length=ACTION_ENTRY_LIMIT),
]
"""One instruction per thing to run."""

EnvironmentInstructions = Annotated[
    dict[StandardEnvironment | CustomName, ShortText],
    Field(min_length=1, max_length=ACTION_ENTRY_LIMIT),
]
"""One instruction per environment. Each key names an environment, never a method or a tool."""


class StrictModel(BaseModel):
    """Base for every readme type: unknown keys are rejected and values cannot change after loading."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ReleaseStatus(StrEnum):
    """How far the project has been released to customers."""

    ALPHA = "alpha"  # pre-release; no customers
    BETA = "beta"  # running in production with test customers
    STABLE = "stable"  # fully live in production


class SubAbout(StrictModel):
    """Describes one sub-directory of a repository, such as a sub-project of a monorepo."""

    description: DescriptionText = Field(
        description="State what this code is and what it does, for a reader new to the codebase."
    )


class MainAbout(SubAbout):
    """Describes the repository as a whole."""

    users: ShortText = Field(description="Name who uses the project, or the customer it is built for.")
    status: ReleaseStatus = Field(description="Pick how far the project has been released to customers.")


class Actions(StrictModel):
    """Fixed set of actions. Each is optional and holds one instruction per name.

    Write each instruction as an imperative sentence pointing directly at the command or code.
    Example: "Run `make evals` using `Makefile`; scores print to the terminal."

    - Use the standard names. Use a custom name only when the user explicitly asks for one.
    - Put any other procedure under `run` with a custom name, only when the user explicitly asks.
    - Give the one canonical way to carry out each procedure.
    - Keep high-level, mission-critical actions in the main readme.
    - Never describe one procedure in more than one readme.
    """

    run: RunInstructions | None = Field(
        default=None,
        description="Give the one way to run each target. Prefer the `StandardRunTarget` names.",
    )
    deploy: EnvironmentInstructions | None = Field(
        default=None,
        description="Give the one way to deploy to each environment. Prefer the `StandardEnvironment` names.",
    )
    access: EnvironmentInstructions | None = Field(
        default=None,
        description="Give the one way to reach each environment, such as SSH or API. Never include credentials.",
    )


class PinnedLocation(StrictModel):
    """One file or directory of absolute strategic interest. Not a directory listing."""

    path: RelativePath = Field(
        description="Give an existing file or directory, relative to the directory of this readme."
    )
    purpose: ShortText = Field(description="Say why this location matters to someone working on the project.")


class ExternalResource(StrictModel):
    """One resource outside the repository that work on the project depends on. Not a bookmark list."""

    url: WebAddress = Field(description="Give the link to the resource. Never include credentials in it.")
    purpose: ShortText = Field(description="Say what the resource is and when to use it.")
    access: ShortText | None = Field(
        default=None,
        description="Say how to get in if it needs sign-in, a VPN, or a secret. Never include credentials.",
    )


class Readme(StrictModel):
    """Sections shared by every `README.yml`.

    Set `secrets` and `hosting` once, in the main readme.
    Set one in a sub-readme only when its answer differs from the main readme.

    Examples:
        secrets: "Load variables from `.env`."
        hosting: "AWS us-east-1; resources are defined with Terraform in `infrastructure/`."
    """

    actions: Actions = Field(
        default_factory=Actions,
        description="Fill in only the actions this project supports.",
    )
    secrets: ShortText | None = Field(
        default=None,
        description="Instruct how to load secrets, naming the tool or file. Never include a secret value.",
    )
    hosting: ShortText | None = Field(
        default=None,
        description="Name the provider and where its resources are defined. Never list individual resources.",
    )
    pinned_locations: tuple[PinnedLocation, ...] = Field(
        default=(),
        max_length=PINNED_LOCATION_LIMIT,
        description="List locations of absolute strategic interest, most important first.",
    )
    external_resources: tuple[ExternalResource, ...] = Field(
        default=(),
        max_length=EXTERNAL_RESOURCE_LIMIT,
        description="List resources outside the repository that the work depends on, most important first.",
    )


class MainReadme(Readme):
    """The `README.yml` at the top level of a repository."""

    about: MainAbout = Field(description="Describe the repository as a whole.")


class SubReadme(Readme):
    """A `README.yml` in a sub-directory of a repository."""

    about: SubAbout = Field(description="Describe only this sub-directory.")
