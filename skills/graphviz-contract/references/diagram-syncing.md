# Diagram Syncing

For managing diagram syncs, run the following commands from the target repository.
The commands require [uv](https://docs.astral.sh/uv/); replace the example skill path with
the actual installed path. The script commands read `diagrams.yml` and covered files from
Git's staged snapshot; unstaged edits are excluded.

| Command | Description |
| --- | --- |
| `git add -- <paths...>` | Stage selected source, diagram, or `diagrams.yml` files; stage updated checkpoints again before `check`. |
| `uv run .agents/skills/graphviz-contract/scripts/graphviz_contract.py find --staged` | Find diagrams covering staged changes. |
| `uv run .agents/skills/graphviz-contract/scripts/graphviz_contract.py find src/api/routes.ts` | Find diagrams covering a path. |
| `uv run .agents/skills/graphviz-contract/scripts/graphviz_contract.py check` | Run health checks: `diagrams.yml` schema, matching DOT sources, coverage paths, and checkpoints. |
| `uv run .agents/skills/graphviz-contract/scripts/graphviz_contract.py checkpoint request-flow` | Update the checkpoint after review. |

Stage the intended source changes and `diagrams.yml` before finding affected diagrams. Review each
affected diagram at its resolution level, update its DOT and PNG if needed, then run `checkpoint`
for that diagram. Stage the resulting `diagrams.yml` and DOT sources before running `check`.
Naming checks enforce lowercase scope-subject syntax and reject numeric date/order tokens and
`vN` version tokens. Names must match across DOT sources and `diagrams.yml` entries. Descriptive naming,
diagram accuracy and descriptions require agent review.

## When to Change the Diagram?

Before syncing source code, compare the linked diagram with the changed code and determine
whether the change affects a diagrammed component, remembering that diagrams show a certain
level of resolution-detail. For example, if a code change entails a detail not reflected in the diagram,
no change is required and the sync can be executed as-is. Only modify diagrams when the change affects a
diagrammed facet or detail.

Before modifying diagrams, read [Writing and Editing](writing-and-editing.md).