---
name: setup-pstack
description: "Review Codex model, effort, workflow and verification preferences for this task."
---

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization. Resolve sibling skills as `../<name>/SKILL.md` from this file.

# Setup pstack

1. Report the effective project rules, sandbox, approval mode, available verification harness and whether the current session exposes delegation tools. Mark unknowns. Never inspect credentials.
2. Ask only for unresolved preferences. Offer session defaults, or a supported model and effort the user names. A small budget means fewer comparisons, a larger budget allows more evidence. Neither grants agent use.
3. Show a table for implementation, verification, reviewers, writing and experiments. Default to the session model for each. Check requested alternatives against the current tool schema or model list. Stop on an unsupported override and report the conflict.
4. Use the agreed preferences for this conversation. If the user explicitly wants persistent project guidance, preview a small named section in AGENTS.md, preserve existing rules and update only that section on approval. Never change account settings or the host's agents.enabled flag.
5. For a specific request to configure project roles or diagnose a managed run, follow [RUNS.md](../../RUNS.md). Only activate roles on explicit request. Preserve existing agent files and project trust settings. Explain that new sessions must actually list the roles.
6. If the project lacks live or formal checks, offer `$pstack:create-verification-skill` or `$pstack:create-formal-verification-skill` and wait for a request.
