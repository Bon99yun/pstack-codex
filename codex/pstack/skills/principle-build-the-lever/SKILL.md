---
name: principle-build-the-lever
description: "Apply to any non-trivial work, not just bulk work: edits, migrations, analyses, checks. Build the tool that does it or proves it (codemod, script, generator, or a reusable project skill) instead of working by hand. The tool is the artifact a reviewer can rerun."
---

Invoke explicitly with `$pstack:principle-build-the-lever`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Build the Lever

When the work isn't trivial, build the tool that does it (a codemod, script, generator, or rerunnable check) instead of doing it by hand. The bar is triviality, not repetition. Skip the tool only for a couple of obvious edits.

- Do the first unit by hand, then build the tool and prove it by rerunning it on that unit. Make it safe to rerun.
- A deterministic tool beats fan-out. When explicitly authorized to use agents, write the recipe, the verification contract, and the fences as one skill the delegates read and cannot edit.
- For read-only requests give a runnable recipe in chat. Write a script only within approved scope. Commit it only when requested.
- Build the smallest script that does or proves the job, never a framework.
