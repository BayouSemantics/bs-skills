---
name: temporary-files
description: Separates permanent files from temporary files. Use before writing documents, notes, plans, or one-off scripts.
metadata:
    author: Cody Kingham
---

# Temporary Files

This project strictly separates permanent files from temporary files:

- **Permanent**: committed code & documentation; a long-term part of the codebase
- **Temporary**: plans, notes, findings, drafts, & one-off scripts; never committed

Previous AI agents may have written temporary files in this project. Do not rely on them unless asked.

# Before Writing a File

Always ask yourself: "Is this a permanent part of the codebase, given long-term development, or is it temporary?"
Ask the user when unsure.

- Temporary files go only in the system temp dir (e.g. `/tmp`) or the `temporary` places listed in
  `temporary_files.yml`
- Scratch code & one-off code is temporary
- Permanent code goes where the project structure dictates (e.g. under `src` or equivalent)
- Human-readable documentation is strictly gated: it requires explicit user approval &
  an `approved_docs` entry in `temporary_files.yml`. Never decide to add documentation yourself.
- Pre-commit hooks block every other `.md` / `.mdx` file from commits

# Editing Documentation

Changes to `approved_docs` files & to `temporary_files.yml` require explicit user authorization.

Proposed changes to approved docs should be clearly explained to the user.

`temporary_files.yml` is defined in [temporary_files_typing.py](scripts/temporary_files_typing.py).
You are to never edit the typing file, unless clearly and explicitly asked by the user.

# Information Staleness

Temporary files are mostly from previous work and may be stale. They should not be trusted as
reliable or authoritative. Permanent code is the most authoritative, followed by
approved documentation.

# Setup

Read [setup](references/setup.md) when setting up projects.
