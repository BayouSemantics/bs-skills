---
name: pr-checks
description: Describes the required checks when making pull requests. Use before creating a pull request.
metadata:
    author: Cody Kingham
---

# PR Process

All code must be subjected to thorough review using the following supplied skills before raising a PR:

- `banned-comments`: check new code for banned comments
- `cruft-removal`: check new code for cruft
- `temporary-files`: check for non-compliant files, or docs which did not receive explicit human approval
- `readme`: check whether any `README.yml` files need updating (should be rare)

Fix your code before pushing and raising the PR.
