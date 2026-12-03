---
name: cruft-removal
description: Describes codebase cruft and how to remove it. Use when cleaning and auditing codebase.
metadata:
    author: Cody Kingham
---

# Cruft Removal

Coding with AI agents often leaves behind cruft. When asked to clean up cruft, perform
an audit with subagents (where available) to identify:

- temporary or stale files and folders not relevant to long term codebase development
- process files or runtime assets
- duplicate information rather than a single source of truth
- narratival code comments, or comments which duplicate / compete with authoritative documentation
- orphaned code that is no longer in use or no longer relevant
- stale or orphaned tests
- git leftovers like stale branches, worktrees, etc.
- inconsistent documentation
- stale documentation that describes code, paths, or commands that no longer exist
- bloat or over-engineering (see the `over-engineering` skill, if installed)
- debug leftovers, unused dependencies and configuration, and empty placeholder files

Confirm each finding before listing it (e.g. search for references to code that appears orphaned).

List these out to the user and suggest a removal strategy:

- Favor deletion over migration (moving content to a permanent home) unless it appears the cruft
  is truly useful (apply a high threshold).
- For duplicate or inconsistent information, name the copy to keep. Code is the authority.
- Mark deletions which git cannot recover (untracked files, unmerged branches, stashes).
- Update centralized, authoritative documentation (e.g. `README.yml`, if present) to prevent future duplication.
- Suggest ignore rules for runtime assets which will regenerate.

Do not delete cruft until receiving explicit approval from the user. After deletion, run the
project's tests & checks to confirm nothing broke.
