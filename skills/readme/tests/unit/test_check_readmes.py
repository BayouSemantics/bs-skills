"""Each rule of the readme check reports the problem it exists to catch, and nothing else."""

from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Any

import yaml
from check_readmes import Problem, ReadmeChecker


class FixedFileLister:
    """Stands in for Git by listing exactly the files a test wrote."""

    def __init__(self, files: Sequence[PurePosixPath]) -> None:
        self._files = files

    def list_files(self) -> Sequence[PurePosixPath]:
        return self._files


def check(root: Path, files: dict[str, Any]) -> list[Problem]:
    """Write `files` under `root` and check them. Mappings are written as YAML, text is written as is."""
    for name, content in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content if isinstance(content, str) else yaml.safe_dump(content))
    lister = FixedFileLister([PurePosixPath(name) for name in files])
    return ReadmeChecker(root=root, lister=lister).check()


def paths(problems: list[Problem]) -> list[str]:
    return [str(problem.path) for problem in problems]


def test_valid_main_and_sub_readme_pass(tmp_path: Path, main_content: dict, sub_content: dict) -> None:
    problems = check(
        tmp_path,
        {
            "README.yml": main_content,
            "infrastructure/main.tf": "",
            "services/web/README.yml": sub_content,
            "services/web/src/app.ts": "",
        },
    )

    assert problems == []


def test_missing_main_readme_is_reported(tmp_path: Path, sub_content: dict) -> None:
    problems = check(tmp_path, {"services/web/README.yml": sub_content, "services/web/src/app.ts": ""})

    assert paths(problems) == ["README.yml"]
    assert "missing" in problems[0].message


def test_misspelled_yaml_readmes_are_reported(tmp_path: Path, main_content: dict) -> None:
    problems = check(
        tmp_path,
        {
            "README.yml": main_content,
            "infrastructure/main.tf": "",
            "services/api/README.yaml": "about: {}",
            "services/web/Readme.yml": "about: {}",
        },
    )

    assert sorted(paths(problems)) == ["services/api/README.yaml", "services/web/Readme.yml"]
    assert "rename to README.yml" in problems[0].message


def test_readmes_in_other_formats_are_left_alone(tmp_path: Path, main_content: dict) -> None:
    problems = check(
        tmp_path,
        {
            "README.yml": main_content,
            "infrastructure/main.tf": "",
            "README.md": "# Landing page",
            "docs/readme.txt": "notes",
            "tools/README": "notes",
            "scripts/readme_typing.py": "",
        },
    )

    assert problems == []


def test_invalid_yaml_is_reported(tmp_path: Path) -> None:
    problems = check(tmp_path, {"README.yml": "about: [unclosed"})

    assert paths(problems) == ["README.yml"]
    assert "invalid YAML" in problems[0].message


def test_empty_file_is_reported(tmp_path: Path) -> None:
    problems = check(tmp_path, {"README.yml": ""})

    assert paths(problems) == ["README.yml"]


def test_repeated_key_is_reported(tmp_path: Path) -> None:
    text = (
        "about: {description: A project., users: Some users., status: beta}\n"
        "actions:\n"
        "  access:\n"
        "    production: First way in.\n"
        "    production: Second way in.\n"
    )

    problems = check(tmp_path, {"README.yml": text})

    assert paths(problems) == ["README.yml"]
    assert "repeated key 'production'" in problems[0].message


def test_top_level_readme_is_held_to_the_main_model(tmp_path: Path, sub_content: dict) -> None:
    problems = check(tmp_path, {"README.yml": sub_content, "src/app.ts": ""})

    assert {problem.message.split(":")[0] for problem in problems} == {"about.users", "about.status"}


def test_sub_directory_readme_is_held_to_the_sub_model(tmp_path: Path, main_content: dict) -> None:
    files = {"README.yml": main_content, "infrastructure/main.tf": ""}
    sub = {"about": {"description": "A sub-project.", "status": "beta"}}

    problems = check(tmp_path, {**files, "services/web/README.yml": sub})

    assert paths(problems) == ["services/web/README.yml"]
    assert problems[0].message.startswith("about.status:")


def test_missing_pinned_path_is_reported(tmp_path: Path, main_content: dict) -> None:
    problems = check(tmp_path, {"README.yml": main_content})

    assert paths(problems) == ["README.yml"]
    assert "infrastructure" in problems[0].message


def test_pinned_path_is_resolved_from_the_directory_of_its_readme(
    tmp_path: Path, main_content: dict, sub_content: dict
) -> None:
    files = {"README.yml": main_content, "infrastructure/main.tf": "", "services/web/README.yml": sub_content}

    # `src` exists at the repository root, but the sub-readme pins `services/web/src`.
    problems = check(tmp_path, {**files, "src/app.ts": ""})

    assert paths(problems) == ["services/web/README.yml"]


def test_identical_action_text_in_two_readmes_is_reported(
    tmp_path: Path, main_content: dict, sub_content: dict
) -> None:
    sub_content["actions"] = {"run": {"local": main_content["actions"]["run"]["local"]}}
    files = {"README.yml": main_content, "infrastructure/main.tf": "", "services/web/src/app.ts": ""}

    problems = check(tmp_path, {**files, "services/web/README.yml": sub_content})

    assert paths(problems) == ["services/web/README.yml"]
    assert "actions.run.local" in problems[0].message
    assert "README.yml" in problems[0].message


def test_identical_action_text_in_sibling_sub_readmes_is_reported(
    tmp_path: Path, main_content: dict, sub_content: dict
) -> None:
    files = {
        "README.yml": main_content,
        "infrastructure/main.tf": "",
        "services/api/README.yml": sub_content,
        "services/api/src/app.py": "",
        "services/web/README.yml": sub_content,
        "services/web/src/app.ts": "",
    }

    problems = check(tmp_path, files)

    assert paths(problems) == ["services/web/README.yml"]


def test_same_action_name_with_different_text_passes(tmp_path: Path, main_content: dict, sub_content: dict) -> None:
    sub_content["actions"] = {"run": {"local": "Run `npm run dev` from this directory."}}
    files = {"README.yml": main_content, "infrastructure/main.tf": "", "services/web/src/app.ts": ""}

    problems = check(tmp_path, {**files, "services/web/README.yml": sub_content})

    assert problems == []


def test_sub_readme_repeating_main_secrets_or_hosting_is_reported(
    tmp_path: Path, main_content: dict, sub_content: dict
) -> None:
    sub_content["secrets"] = main_content["secrets"]
    sub_content["hosting"] = main_content["hosting"]
    files = {"README.yml": main_content, "infrastructure/main.tf": "", "services/web/src/app.ts": ""}

    problems = check(tmp_path, {**files, "services/web/README.yml": sub_content})

    assert paths(problems) == ["services/web/README.yml"] * 2
    assert [problem.message.split(" ")[0] for problem in problems] == ["secrets", "hosting"]


def test_sub_readme_with_different_secrets_and_hosting_passes(
    tmp_path: Path, main_content: dict, sub_content: dict
) -> None:
    sub_content["secrets"] = "Load variables from `services/web/.env`."
    sub_content["hosting"] = "Vercel; project settings are defined in `vercel.json`."
    files = {"README.yml": main_content, "infrastructure/main.tf": "", "services/web/src/app.ts": ""}

    problems = check(tmp_path, {**files, "services/web/README.yml": sub_content})

    assert problems == []
