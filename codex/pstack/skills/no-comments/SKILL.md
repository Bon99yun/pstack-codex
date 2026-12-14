---
name: no-comments
description: "Audit comments and suppressions, then apply only requested, evidence-backed changes."
---

Work directly and sequentially by default. Never delegate unless the user explicitly requests agents for this task and the session allows it. Before any delegation read [the Codex protocol](../../CODEX.md). Stay within requested writes and sandbox permissions. External writes, commits, installs and destructive actions need specific authorization. Resolve sibling skills as `../<name>/SKILL.md` from this file.

# No comments

Default to a read-only audit. Edit only if the user requested changes.

## Scope

Use the caller's files or diff. Otherwise use the current diff against the base branch, default `main`, including the working tree.

## Steps

1. Apply the [comment reviewer checklist](references/comment-sicko.md) directly and record proposed deletions, protected exceptions and reshape targets.
2. Trace ambiguous claims to source or **why**. Keep uncertain constraints, licenses and justified suppressions. For review-only tasks report findings and stop.

3. Fix trivial accepted flags directly by deleting a dead path, dropping a parameter, or using the real API. If any fix needs a shape, run `$pstack:architect` once for the accepted set and surrounding code. Stop at the sketch. Architect shapes. Step 4 implements.
4. Implement the smallest root-cause fix in scope. Remove every named workaround. If the root cause is out of scope, land the smallest in-scope fix and report the rest open. The **principle-fix-root-causes** and **principle-redesign-from-first-principles** skills guide intent only. Neither authorizes widening the fence nor fixing instances outside it. Never bolt on symptom guards.
5. Constraint comments say `do not remove`, `do not change wording`, or `talk to X before changing`. Leave keeps about things we cannot change. Offer the cheapest in-scope type, runtime, test, or CI lint. Wait for interactive approval. Unattended and eval require caller pre-approval. If approved, encode then delete. Otherwise keep, report the constraint open, and sketch out-of-scope work.
6. Report the deletion count, restored comments, `REVIEW` keeps, reruns, architect sketch, fixes, encoding offers, encodings, unenforced constraints, and other open work.
