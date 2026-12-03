# Writing & Editing Readmes

The following rules must be strictly adhered to:

- Adding & editing a `README.yml` requires explicit human approval
- Simple repos should usually have only one top-level `README.yml` unless otherwise authorized or found
- Monorepos should usually have 1 top-level readme and 1 sub-project readme per sub-project (as authorized)
- Top-level readmes should define central mission-critical info & actions; never buried in sub-level

## Writing `README.yml`

The readme structure, its sections, & its limits are defined in [readme_typing.py](../scripts/readme_typing.py).
Its docstrings & field descriptions are your writing instructions; read it in full before writing.
You are to never edit this file, unless clearly and explicitly asked by the user.

- Confirm every command, path, & link exists before writing it
- Leave out any section the project has no answer for; never fill one with `N/A`, `none`, or `TBD`
- Quote any value containing `: ` or ` #`, or starting with a backtick

Your changes will be tested by pre-commit hooks. Correct when those fail.

## Editing `README.yml`

When your change makes a readme entry false (moved path, renamed command, new environment),
propose the readme fix in the same change.

## Clear, Concise, Information Dense

Readme entries are character-limited. Use clear terminology & convey information concisely & densely.
When selecting terminology, do not assume familiarity with the codebase.
