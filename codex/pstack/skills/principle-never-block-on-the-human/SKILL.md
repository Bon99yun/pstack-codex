---
name: principle-never-block-on-the-human
description: "Apply when tempted to ask 'should I do X?' on reversible work."
---

Invoke explicitly with `$pstack:principle-never-block-on-the-human`.

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Inherit model and effort. Use only exposed tools. Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization.

Check the requested project, working directory and applicable AGENTS.md rules. Keep read-only work in chat. Resolve resources from this loaded SKILL.md and sibling skills as `../<name>/SKILL.md`, including the `principle-` prefix for principles. Quote absolute tool paths and run from the target project. Never edit the installed plugin or start another CLI as a fallback.

Before each authorized new commit, including commit-and-push, read and follow [deslop](../deslop/SKILL.md) here. Review the exact patch, clean only safe in-scope code and verify the final candidate. Stop on failure or drift. Never edit or create a commit for review-only or push-only requests.

# Never Block on the Human

Make reasonable choices within the user's request. Approval and sandbox limits always apply.

- Take authorized reversible steps and explain choices. Keep read-only tasks read-only.
- Report unrelated issues separately.
- Irreversible actions (force-push, delete production data, send external messages) still require confirmation.
- Reversibility alone grants no permission.
- Product direction comes from the human. Execution should not block.
