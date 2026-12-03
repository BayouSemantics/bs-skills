---
name: directory-creation
description: Defines directory creation preferences. Read before writing new directories.
metadata:
    author: Cody Kingham
---

# High Level Directories

High level directories (the top three levels of the project) are major architectural concerns.
Never create high level directories without explicit permission. Get user's sign-off
on the name, especially. Always consider first whether an existing directory is a better
fit for your additions. Directories which exist as part of source code structure, or as a
repeatable pattern (e.g. `runs/12345/*`) do not need explicit approval.

# Short, Descriptive Names

Prefer short, descriptive names for non-source-code directories (e.g. `libs`, `web-app`, `server`,
`evals`, `docs`).

Source code dirs should be descriptive and clear.

# Lumping vs. Splitting

Directory structure should be organized for optimal discovery of relevant files.
Balance lumping (combining dirs, reusing dirs) with splitting. A dir should not
contain too many sub-dirs (unless it is a leaf node with data). A reasonable
threshold is between 5-10 max per level.
