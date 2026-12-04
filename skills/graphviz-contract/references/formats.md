# Standard File Formats

## `diagrams.yml`

`diagrams.yml` indexes every maintained diagram. It is used to discover relevant diagrams and to track
each diagram's review against source code (see [Determining Resolution Level](writing-and-editing.md#determining-resolution-level)
and [Diagram Syncing](diagram-syncing.md)). The `check` command validates it against `scripts/diagrams_typing.py`.

All maintained diagrams should receive an entry. Entries should be organized in ascending order of granularity,
with highest-level diagrams at the top, and low-level systems toward the bottom. Keep related diagrams together
to aid discoverability.

```yaml
about: Graphviz diagram contracts; read, edit, and sync them with the graphviz-contract skill.
diagrams:
- name: api-request-flow
  description: How an API request moves from routing to the configured handlers.
  paths:
  - src/api/
  - src/config.ts
  checkpoint: sha256:...
```

| Field | Rule |
| --- | --- |
| `about` | Exactly the standard text above. |
| `name` | Basename of the diagram's DOT and PNG files (see [Naming](writing-and-editing.md#naming)). |
| `description` | One line, max 200 characters. |
| `paths` | Repository-relative; a trailing `/` covers a directory recursively. Each must match at least one file in Git's staged snapshot and must not cover `diagrams.yml`. |
| `checkpoint` | Maintained by the `checkpoint` command, which rewrites the file in the layout above. |
