---
name: banned-comments
description: Describes banned code comments. Use before writing or editing source code.
metadata:
    author: Cody Kingham
---

# Banned Code Comments

Most code comments are banned, regardless of the library.

The following types of comments are especially BANNED:

- Development history: phases, plan codes, dates, issue numbers, "legacy", what was tried
- Labels from planning documents (e.g. "(G1 protocol)", "(v2 D2 + D3)", "(decision Q10)", "(D09)")
- Behavior contracts, rationales or explanations for design decisions
- Architectural tours or maps pointing to other places in the codebase
- Observations, findings, experimental results
- Recommendations, TODOs (BANNED!), future plans
- Process policy (rules for how people or agents must change the code) e.g. ("treat them as data, not as code to tidy")
- Coined experiment jargon (e.g. "guards the proposer's licensing claim")
- "who reads this", i.e. lists of consumers of a module
- Procedures, how to run or operate, commands, usage blocks
- Comments inside `__init__` or other package indexes that list their submodules

The rule is: Let the code speak for itself. Use descriptive class, function, and variable names.
Write clear code that is self-documenting and simple. Policies, planning, and history are never put into
code comments.

**Comments should be very rare and a comment should have strong justification for being there!**

## Docstrings

Writing good docstrings is a normal part of code development and is allowed, with restraint.
Docstrings should be very brief and descriptive. They should never contain any of the
banned patterns above. Docstrings may contain parameter definitions, but these must always be
kept succinct and descriptive.

Module strings must be kept to single line descriptions unless there is explicit user approval otherwise.

One exception may be made to the above: where docstrings become part of an agent's context
window and provide critical description and guidance, as in the case of tools (e.g. Langchain),
more extended guidance is allowed.

## Makefiles, Dockerfiles, YAML, etc.

Minimal comments are allowed in these documents. But they should be no longer than 100 characters
each and single-lined. Exceptions must be explicitly authorized by the user.

## Comment Cleanup

When you find banned patterns, delete the comment entirely. In the rare case that the information
is worth preserving, you may ask the user where to store the new information permanently.

## Comment Audit

If asked to audit a codebase for banned comments, fan out subagents. Confirm their findings
and provide the user with a table of proposed deletions and which banned pattern they follow.
Upon user approval, delete the banned comments.
