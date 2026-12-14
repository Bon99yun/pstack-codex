---
name: poteto-help
description: "Explain pstack for Codex, locate installed tools, choose a workflow and suggest an example prompt."
---

Invoke explicitly with `$pstack:poteto-help`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Help

Answer without starting the workflow. Show a literal `$pstack:how trace the login request without edits` example for navigation or use the requested skill instead. For terminal examples put the entire prompt in single quotes to avoid shell expansion. Read the relevant sibling skill and give one copyable prompt, the expected evidence and the relevant file path. Use [recipes](references/recipes.md) or [prompting](references/prompting.md) for examples.

- Setup and routing → `$pstack:setup-pstack`, `$pstack:poteto-mode` and its playbooks.
- Understand → how, why, teach, recall, ketchup. Refine a request with sharpen or reframe.
- Design and implement → architect, arena, figure-it-out, tdd and the matching principle.
- Review → blast-radius, interrogate or no-prose. Use `$pstack:unslop` for prose and `$pstack:no-comments` for a comment audit.
- Clean changed code → `$pstack:deslop review the staged diff without edits`. A pstack request to make a commit already includes this review and final checks. No Git hook or separate installation.
- Verify → create-verification-skill, maintain-verification-skill, their formal variants and statechart.
- Compare or partition → arena or swarm. Invoking either alone runs the passes sequentially. See [Codex limits](../../CODEX.md).
- Optional native roles, bounded CLI execution and recovery → [RUNS.md](../../RUNS.md). Explain the opt-in gates without starting a run.
- Explain decisions → show-me-your-work, benchmark-checklist, technical-writing.

For a complete list enumerate the sibling SKILL.md files and their descriptions. Never promise an ongoing monitor or automatic activation.

## Find the installed tools

Use the absolute `<path>` supplied with this loaded skill. Set `skill_dir` to its parent and `plugin_root` to the directory two levels above that. These are local shell variables, not exported by Codex. Resolve them again after updates. Keep the user's current `CODEX_HOME` and use the target project as the working directory. For a Git project confirm `git rev-parse --show-toplevel` before changing directories.

For launcher help or diagnostics requested by the user, read [RUNS.md](../../RUNS.md). With dependencies already present, use `python3 "$plugin_root/scripts/pstack_codex.py" --help`, then `doctor` or `agents status`. These commands do not start a model turn. Report installed files separately from the roles visible to a fresh CLI. Do not run a plan or install anything to answer a help question.
