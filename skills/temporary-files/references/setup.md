# Setup

1. Ask the user where temporary files may live (e.g. `.scratch/`); add each place to `.gitignore`
2. Show the user the project's committed `.md` / `.mdx` files, grouped by folder; ask which are approved documentation
3. Confirm with the user: delete the rest, or move them to a temporary place
4. Write `temporary_files.yml` at the repo root
5. Install the pre-commit hooks (below) & fix until the check passes

## `temporary_files.yml`

Entries use `.gitignore` pattern syntax.

```yaml
approved_docs:   # documentation the user approved; changes require user authorization
  - README.md
temporary:       # places for temporary files; each must also be a line in `.gitignore`
  - .scratch/
```

## Pre-commit Hooks

Requires [uv](https://docs.astral.sh/uv/), [pre-commit](https://pre-commit.com/#installation), &
[APM](https://github.com/microsoft/apm) with a committed `apm.lock.yaml`. Installed skills are not committed.

Move any other hook manager (e.g. a `core.hooksPath` folder) into `.pre-commit-config.yaml` as local hooks,
& run `pre-commit run --all-files` in CI.

Merge into `.pre-commit-config.yaml`, pointing the two paths at the installed skill:

```yaml
repos:
  - repo: local
    hooks:
      - id: temporary-files-blocked
        name: Check documents are gated
        entry: uv run .agents/skills/temporary-files/scripts/check_temporary_files.py check
        language: system
        always_run: true
        pass_filenames: false
      - id: approved-docs-locked
        name: Block unauthorized changes to documents
        entry: uv run .agents/skills/temporary-files/scripts/check_temporary_files.py locked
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
| `pre-commit run temporary-files-blocked --all-files` | Run the document check by hand |
| `SKIP=approved-docs-locked git commit` | Commit a change to `temporary_files.yml` or an approved document the user explicitly authorized |
| `apm install` | Install the skills after cloning |
| `rm -r <skill folder> && apm install` | Restore a skill which `skills-unmodified` reports as modified |
