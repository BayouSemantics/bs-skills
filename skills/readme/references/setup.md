# Setup

1. Read [readme_typing.py](../scripts/readme_typing.py)
2. Ask the user which optional sections apply to this project
3. Q&A with the user for the required fields & the chosen sections only
4. Write the readmes per [writing & editing](writing-and-editing.md)
5. Install the pre-commit hooks (below) & fix until the check passes

## Existing Readmes

If the project has a `README.md` or similar, first read it & reuse what answers a `README.yml` field.

## Pre-commit Hooks

Requires [uv](https://docs.astral.sh/uv/) & [pre-commit](https://pre-commit.com/#installation).
Merge into `.pre-commit-config.yaml`, pointing both paths at the installed skill:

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
      - id: readme-scripts-locked
        name: Block edits to the readme standard
        entry: Readme standard scripts are locked. Skip only for an install, upgrade, or edit the user explicitly asked for (SKIP=readme-scripts-locked)
        language: fail
        files: ^\.agents/skills/readme/scripts/
```

| Command | Purpose |
| --- | --- |
| `pre-commit install` | Enable the hooks |
| `pre-commit run readme-valid --all-files` | Run the readme check by hand |
| `SKIP=readme-scripts-locked git commit` | Commit a skill install, upgrade, or edit the user explicitly asked for |
