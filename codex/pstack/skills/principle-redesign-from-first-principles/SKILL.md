---
name: principle-redesign-from-first-principles
description: "Apply when integrating a new requirement into an existing design."
---

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization. Resolve sibling skills as `../<name>/SKILL.md` from this file.

# Redesign From First Principles

When integrating a change, don't bolt it onto the existing design. Redesign as if the requirement had been a foundational assumption from the start.

- Read all affected files and understand the current design
- Ask: "if we were writing this from scratch with this new requirement, what would we build?"
- Propagate the change through every reference: types, docs, examples, rationale sections
- Think about the whole redesign, then deliver it incrementally

This is the method for preserving option value when integrating changes into an existing design.
