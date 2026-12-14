---
name: principle-never-block-on-the-human
description: "Apply when tempted to ask 'should I do X?' on reversible work."
---

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization. Resolve sibling skills as `../<name>/SKILL.md` from this file.

# Never Block on the Human

Make reasonable choices within the user's request. Approval and sandbox limits always apply.

- Take authorized reversible steps and explain choices. Keep read-only tasks read-only.
- Report unrelated issues separately.
- Irreversible actions (force-push, delete production data, send external messages) still require confirmation.
- Reversibility alone grants no permission.
- Product direction comes from the human. Execution should not block.
