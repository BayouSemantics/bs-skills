# Setup

1. Read [readme_typing.py](../scripts/readme_typing.py)
2. Ask the user which optional sections apply to this project
3. Q&A with the user for the required fields & the chosen sections only
4. Write the readmes per [writing & editing](writing-and-editing.md)
5. Install the pre-commit hooks (below) & fix until the check passes

## Existing Readmes

If a project has pre-existing `README.md` files or similar, follow the [migration-guide](migration-guide.md)

## Pre-commit Hooks

Requires [uv](https://docs.astral.sh/uv/), [pre-commit](https://pre-commit.com/#installation), &
[APM](https://github.com/microsoft/apm) with a committed `apm.lock.yaml`. Installed skills are not committed.

Move any other hook manager (e.g. a `core.hooksPath` folder) into `.pre-commit-config.yaml` as local hooks,
& run `pre-commit run --all-files` in CI.

Merge into `.pre-commit-config.yaml`, pointing the path at the installed skill:

```yaml
repos:
  - repo: local
    hooks:
      - id: readme-valid
        name: Check README.yml files
        entry: uv run .agents/skills/readme/scripts/check_readmes.py
        language: system
        always_run: true
        pass_filenames: false
      - id: skills-unmodified
        name: Check installed skills are unmodified
        entry: apm audit --ci
        language: system
        always_run: true
        pass_filenames: false
```

`skills-unmodified` is shared across skills; add it once.

| Command | Purpose |
| --- | --- |
| `pre-commit install` | Enable the hooks |
| `pre-commit run readme-valid --all-files` | Run the readme check by hand |
| `apm install` | Install the skills after cloning |
| `rm -r <skill folder> && apm install` | Restore a skill which `skills-unmodified` reports as modified |
