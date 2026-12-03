---
name: over-engineering
description: Identifies signs of over-engineering. Use when auditing a codebase or doing architectural design.
metadata:
    author: Cody Kingham
---

# Over-Engineering

Over-engineering is a major hallmark of AI generated code. The following diagnostic questions can be used to identify
over-engineering:

- Given the codebase's release-status (e.g. alpha, beta, stable), does this code go beyond what is typical?
- Does the code sacrifice too much agility in return for thoroughness or caution?
- Hashing, versioning, sha-sums: it's really not necessary for the majority of use cases outside of security.
  Versioning should usually not be stored in file names.
- Does the code implement overly restrictive limits, narrow or ungracious max turns, timeouts, token limits, caps, etc.,
  which starve the program of power needed for efficient and effective operation? (especially common in ML workflows)
- Does the code guard against an unlikely, low-stakes scenario?

If asked, use subagents to identify likely areas of over-engineering in the codebase. Confirm these yourself once
they have offered suggestions. Discuss refactoring and deletion strategies with the user, being clear about blast
radius of proposed changes. Do not refactor until receiving explicit approval from the user on the refactoring plan.
