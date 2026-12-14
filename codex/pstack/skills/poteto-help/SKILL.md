---
name: poteto-help
description: "Explain pstack for Codex, choose a workflow and suggest an example prompt."
---

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization. Resolve sibling skills as `../<name>/SKILL.md` from this file.

# Help

Answer without starting the workflow. Read the relevant sibling skill and give one copyable prompt, the expected evidence and the relevant file path. Use [recipes](references/recipes.md) or [prompting](references/prompting.md) for examples.

- Setup and routing → `$pstack:setup-pstack`, `$pstack:poteto-mode` and its playbooks.
- Understand → how, why, teach, recall, ketchup. Refine a request with sharpen or reframe.
- Design and implement → architect, arena, figure-it-out, tdd and the matching principle.
- Review → blast-radius, interrogate, no-comments, no-prose, unslop.
- Verify → create-verification-skill, maintain-verification-skill, their formal variants and statechart.
- Compare or partition → arena or swarm. Invoking either alone runs the passes sequentially. See [Codex limits](../../CODEX.md).
- Optional native roles, bounded CLI execution and recovery → [RUNS.md](../../RUNS.md). Explain the opt-in gates without starting a run.
- Explain decisions → show-me-your-work, benchmark-checklist, technical-writing.

For a complete list enumerate the sibling SKILL.md files and their descriptions. Never promise an ongoing monitor or automatic activation.
