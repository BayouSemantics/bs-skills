# Migration Guide for Readme

If a project already contains `README.md` or other similar files, migration is required.

Conduct a thorough audit and index all the pre-existing readme documentation. Also identify
`.md` documents which contain low level details which are either 1) already readable in the codebase
directly, or 2) clarified by a well-designed `README.yml`. The goal is to remove overly-detailed
documentation that an agent could reconstruct more reliably from authoritative sources.

Discuss with the user which projects should keep a `README.md` as a human landing page.
Most lower level libraries and packages should not get one, but rather a `README.yml`.

Provide the user with a table of `README.md` files you find and suggested action: DELETE, MIGRATE TO .yml,
MOVE TO TEMPORARY FILE LOCATION.

DO NOT move documentation to code comments. This pattern is banned unless the user explicitly
approves a specific instance.