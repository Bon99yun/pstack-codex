---
name: setup-pstack
description: "Review Codex model, effort, workflow and verification preferences for this task."
---

Invoke explicitly with `$pstack:setup-pstack`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Setup pstack

1. Report the effective project rules, sandbox, approval mode, available verification harness and whether the current session exposes delegation tools. Mark unknowns. Never inspect credentials.
2. Ask only for unresolved preferences. Offer session defaults, or a supported model and effort the user names. A small budget means fewer comparisons, a larger budget allows more evidence. Neither grants agent use.
3. Show a table for implementation, verification, reviewers, writing and experiments. Default to inheritance for each. Respect role and host defaults. Never assume a model name from past sessions. Check requested alternatives against the current tool schema or model list. Stop on an unsupported override and report the conflict.
4. Use the agreed preferences for this conversation. If the user explicitly wants persistent project guidance, preview a small named section in AGENTS.md, preserve existing rules and update only that section on approval. Never change account settings or the host's agents.enabled flag.
5. For a specific request to configure project roles or diagnose a managed run, follow [RUNS.md](../../RUNS.md). Only activate roles on explicit request. Preserve existing agent files and project trust settings. Explain that new sessions must actually list the roles.
6. If the project lacks live or formal checks, offer `$pstack:create-verification-skill` or `$pstack:create-formal-verification-skill` and wait for a request.

## Find the installed tools

Use the absolute `<path>` supplied with this loaded skill. Set `skill_dir` to its parent and `plugin_root` to the directory two levels above that. These are local shell variables, not exported by Codex. Resolve them again after updates. Keep the user's current `CODEX_HOME` and use the target project as the working directory. For a Git project confirm `git rev-parse --show-toplevel` before changing directories.

For launcher help or diagnostics requested by the user, read [RUNS.md](../../RUNS.md). With dependencies already present, use `python3 "$plugin_root/scripts/pstack_codex.py" --help`, then `doctor` or `agents status`. These commands do not start a model turn. Report installed files separately from the roles visible to a fresh CLI. Do not run a plan or install anything to answer a help question.
